using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Rendering;
using Mathf = UnityEngine.Mathf;
using Random = System.Random;

namespace FishingSim.Game
{
    /// <summary>
    /// The map's plants and stones as Scenery places them in the Godot game: the woods inside the map and the dense rim
    /// forest (five kinds, fixed meshes per site), bushes, hazel round the trees, boulders by the shore and
    /// on the mountains, and the photographed meadow clumps following the angler (GrassField). Everything is drawn
    /// instanced from prebuilt matrix arrays (no per-frame allocation); placement runs on a worker thread.
    /// </summary>
    public sealed class Forest : MonoBehaviour
    {
        private const float Cell = 64f, TreeNearRange = 130f;
        // Benchmark switch. Both measurements use exactly the same player and HDRP settings.
        internal static readonly bool LegacyMeadow =
            System.Environment.GetEnvironmentVariable("FISHSIM_LEGACY_MEADOW")=="1";
        private static readonly int BladeRangeId=Shader.PropertyToID("_FSBladeRange");
        private static readonly int CanopyLodId=Shader.PropertyToID("_FSCanopyLod");
        private static float BladeRange => LegacyMeadow ? 0f : Settings.Plants switch
            { 0=>0f,1=>3.5f,2=>5f,_=>7f };
        private const float TreeModelCell = 32f;

        /// <summary>The far trees' last distance (m): on the 1:1 maps (kilometres across) every far tree of the whole
        /// map was drawn each frame (~25k on Lake Bled, +8 ms); beyond this the terrain's painted canopy carries the
        /// forest. The small maps never reach it.</summary>
        private static float FarTreeRange => ViewFactor * (LegacyMeadow ? 900f :
            Settings.Plants switch { 0=>440f,1=>500f,2=>650f,_=>900f });
        /// <summary>Far trunks end sooner than the crowns: past ~350 m a trunk is a pixel under its crown (76 k far trunks
        /// on Limestone Gate drew for nothing).</summary>
        private static float FarTrunkRange => 320f * ViewFactor;
        /// <summary>Last draw distance of permanent background trees and outer woodland.</summary>
        private static float HorizonRange => Settings.View switch { 0 => 1600f, 1 => 2600f, _ => 4000f };
        private static readonly int FarTreeEndId = Shader.PropertyToID("_FarTreeEnd");
        private static readonly float[] ModelHeights = { 4.9f, 5.1f, 5.6f, 7f, 4.8f };
        private static readonly Dictionary<string, (Mesh Mesh, Material Material)> TreeModels = new();
        private static readonly string[] Kinds = { "spruce", "oak", "birch", "pine", "willow" };
        private static readonly string[] TreeIds = Array.ConvertAll(Kinds, kind => "trees/" + kind);

        /// <summary>
        /// The user's Meshy plant set (tools/assets/plants_export.py: one unit high, wood + leaf cards, GPU wind): the
        /// models for each forest kind (a tree picks one by its place) and the shrubs near the angler. Missing files
        /// leave the older models (trees/) and the built crowns.
        /// </summary>
        private static readonly string[][] PlantVariants =
        {
            new[] { "spruce" }, new[] { "oak", "maple" }, new[] { "birch", "rowan" }, new[] { "pine" }, new[] { "willow" },
        };
        private static readonly string[] BushVariants = { "rose", "elder", "dogwood", "juniper" };
        private static readonly string[] PlantIds =
            { "plants/spruce", "plants/oak", "plants/maple", "plants/birch", "plants/rowan", "plants/pine", "plants/willow",
              "plants/rose", "plants/elder", "plants/dogwood", "plants/juniper", "plants/hazel" };
        private static readonly Dictionary<string, List<(Mesh Mesh, Material Material)>?> PlantModels = new();

        /// <summary>Poly Haven's CC0 rocks (tools/assets/rocks_export.py: each stone its own model, 4000 triangles, 1 m
        /// across, standing on y = 0), scattered in groups over the slopes.</summary>
        private static readonly string[] RockNames =
        {
            "boulder_01", "rock_07", "rock_09", "rock_face_01", "rock_face_02", "stone_01",
            "rock_moss_set_01_0", "rock_moss_set_01_1", "rock_moss_set_01_2", "rock_moss_set_01_3", "rock_moss_set_01_4", "rock_moss_set_01_5",
            "rock_moss_set_02_0", "rock_moss_set_02_1", "rock_moss_set_02_2", "rock_moss_set_02_3", "rock_moss_set_02_4", "rock_moss_set_02_5", "rock_moss_set_02_6",
        };
        private static readonly string[] RockIds = Array.ConvertAll(RockNames, n => "rocks/" + n);
        private static readonly Dictionary<string, (Mesh Mesh, Material Material)?> RockModels = new();
        private static int RockGroup => 15 + SmallKinds.Length;

        /// <summary>A rock model's mesh and its instanced material (its scan's colour and normal map, moss on top).</summary>
        private static (Mesh Mesh, Material Material)? RockModel(string id)
        {
            if (RockModels.TryGetValue(id, out var done))
                return done;
            var model = ModelLibrary.Spawn(id);
            if (model == null)
                return RockModels[id] = null;
            (Mesh, Material)? result = null;
            foreach (var mf in model.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.sharedMesh == null || !mf.TryGetComponent<MeshRenderer>(out var r) || r.sharedMaterial == null)
                    continue;
                var src = r.sharedMaterial;
                var m = HdLook.Ready(new Material(Materials.Find("FS/RockModel")) { enableInstancing = true, name = id });
                foreach (var n in new[] { "baseColorTexture", "_BaseMap", "_MainTex" })
                    if (src.HasProperty(n) && src.GetTexture(n) is { } t) { m.SetTexture("_MainTex", t); break; }
                foreach (var n in new[] { "normalTexture", "_BumpMap" })
                    if (src.HasProperty(n) && src.GetTexture(n) is { } t) { m.SetTexture("_BumpMap", t); break; }
                m.SetTexture("_Noise", ProcTextures.NoiseField);
                var mesh = Instantiate(mf.sharedMesh);
                var toRoot = model.transform.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                if (toRoot != Matrix4x4.identity)
                {
                    var v = mesh.vertices;
                    var nrm = mesh.normals;
                    for (int i = 0; i < v.Length; i++) v[i] = toRoot.MultiplyPoint3x4(v[i]);
                    for (int i = 0; i < nrm.Length; i++) nrm[i] = toRoot.MultiplyVector(nrm[i]).normalized;
                    mesh.vertices = v;
                    if (nrm.Length > 0) mesh.normals = nrm;
                }
                if (mesh.normals.Length == 0) mesh.RecalculateNormals();
                mesh.RecalculateTangents();
                mesh.RecalculateBounds();
                result = (mesh, m);
                break;
            }
            Destroy(model);
            return RockModels[id] = result;
        }

        /// <summary>A plant model's parts (its wood on FS/PlantBark, its leaves on FS/PlantLeaf), or null.</summary>
        internal static List<(Mesh Mesh, Material Material)>? Plant(string id)
        {
            if (PlantModels.TryGetValue(id, out var done))
            {
                // A map reload can reuse the mesh after the player changes texture quality.
                if (done != null && BarkPicture(id) is { } current)
                    foreach (var (_, material) in done)
                        if (material.shader.name == "FS/PlantBark" && material.mainTexture != current)
                            SetPlantBark(material, id, current);
                return done;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_NO_PLANTS") == "1")
                return PlantModels[id] = null;
            var model = ModelLibrary.Spawn("plants/" + id);
            if (model == null)
                return PlantModels[id] = null;
            var parts = new List<(Mesh, Material)>();
            foreach (var mf in model.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.sharedMesh == null || !mf.TryGetComponent<MeshRenderer>(out var r) || r.sharedMaterial == null)
                    continue;
                bool leaves = mf.name.StartsWith("Leaves") || r.sharedMaterial.name.StartsWith("Leaf");
                var src = r.sharedMaterial;
                var m = HdLook.Ready(new Material(Materials.Find(leaves ? "FS/PlantLeaf" : "FS/PlantBark")) { enableInstancing = true, name = id + (leaves ? " leaves" : " wood") });
                foreach (var n in new[] { "baseColorTexture", "_BaseMap", "_MainTex" })
                    if (src.HasProperty(n) && src.GetTexture(n) is { } t)
                    {
                        m.SetTexture("_MainTex", t);
                        break;
                    }
                // Keep the artist's bark UVs and the leaf atlas independent. Some of the
                // wood materials only carry a colour factor, with no diffuse picture.
                if (!leaves && BarkPicture(id) is { } bark)
                {
                    SetPlantBark(m, id, bark);
                }
                else if (!leaves)
                {
                    foreach (var n in new[] { "baseColorFactor", "_BaseColor", "_Color" })
                        if (src.HasProperty(n))
                        {
                            m.SetColor("_Color", src.GetColor(n));
                            break;
                        }
                }
                // the mesh in the plant's own frame (the node's transform baked in: glTFast may keep it on the node)
                var mesh = Instantiate(mf.sharedMesh);
                var toRoot = model.transform.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                if (toRoot != Matrix4x4.identity)
                {
                    var v = mesh.vertices;
                    var nrm = mesh.normals;
                    for (int i = 0; i < v.Length; i++) v[i] = toRoot.MultiplyPoint3x4(v[i]);
                    for (int i = 0; i < nrm.Length; i++) nrm[i] = toRoot.MultiplyVector(nrm[i]).normalized;
                    mesh.vertices = v;
                    if (nrm.Length > 0) mesh.normals = nrm;
                    mesh.RecalculateBounds();
                }
                if (leaves)
                {
                    // photographed leaves (tools/assets/leaf_atlases.py: four CC0 ambientCG leaves in the Meshy leaf's
                    // colours) in place of the one flat painted leaf every card showed
                    string? photo = TexCache.Find(Path.Combine(GroundLayers.Dir("leaves"), id + "_t"));
                    // mips that keep the leaves' coverage at the cutoff (far crowns went bald with box mips)
                    if (photo != null && TexCache.Picture(photo, Math.Min(GroundLayers.SizeForQuality, 2048), false, true, "leaves_" + id,
                            TextureWrapMode.Clamp, 4, LeafCutoff) is { } leafPicture)
                    {
                        // a sharper mip (a leaf is 50-150 px on screen: the default mip blurred its veins away)
                        leafPicture.mipMapBias = -0.7f;
                        m.SetTexture("_MainTex", leafPicture);
                        m.SetFloat("_Photo", 1f);
                    }
                    // bigger broad leaves (the user: the crowns looked thin from a few metres): each card grows about its stalk
                    // and the conifers' needle sprays much bigger (they were small tufts on bare branches; no more triangles)
                    EnlargeCards(mesh, id is "spruce" or "pine" or "juniper" ? NeedleScale : LeafScale);
                    // fuller crowns (the user: more leaves): a second layer of the cards on Medium plants and up, broad
                    // leaves only (the conifers' needle sprays are dense already; a doubled spruce was 2.2 M triangles)
                    if (Settings.Plants >= 2 && id is not ("spruce" or "pine" or "juniper") && Environment.GetEnvironmentVariable("FISHSIM_LEAVES_SINGLE") != "1")
                        mesh = Densify(mesh);
                    LeafParts.Add(mesh);
                    CrownDepth(mesh, id is "spruce" or "pine" or "juniper");
                    m.SetFloat("_Cutoff", LeafCutoff);
                }
                parts.Add((mesh, m));
            }
            model.SetActive(false);
            Destroy(model);
            Debug.Log($"PLANT {id}: {parts.Count} parts");
            return PlantModels[id] = parts.Count > 0 ? parts : null;
        }

        /// <summary>How much bigger the broad leaves' cards are drawn than the Meshy set cut them (about each stalk).</summary>
        public const float LeafScale = 1.45f;
        /// <summary>The photographed leaves' alpha-test cutoff (FS/PlantLeaf _Cutoff) and the coverage their mips keep.</summary>
        public const float LeafCutoff = 0.45f;
        /// <summary>The grass cards' cutoff (FSGrassCardFrag) and the coverage their mips keep.</summary>
        public const float GrassCutoff = 0.5f;

        /// <summary>
        /// Each leaf vertex's depth in the crown into UV1.x (0 on the crown's outer shell, 1 deep inside: FS/PlantLeaf
        /// darkens the ambient light, thickens the leaf against the sun's light through it and dims the sky's sheen with
        /// it), and the cards' normals bent towards the crown's outward normal (a crown lit as one volume, not as a heap
        /// of flat cards facing every way; FS/PlantLeaf keeps them on both sides). The shell: the crown's centre and
        /// half-sizes from the leaves' bounds, the farthest leaf in each of 16 x 8 directions (smoothed over neighbours).
        /// </summary>
        private static void CrownDepth(Mesh mesh, bool needles)
        {
            var v = mesh.vertices;
            var n = mesh.normals;
            int count = v.Length;
            if (count == 0)
                return;
            var b = mesh.bounds;
            var c = b.center;
            var ext = Vector3.Max(b.extents, Vector3.one * 0.05f);
            const int Az = 16, El = 8;
            var shell = new float[Az * El];
            var bin = new int[count];
            var r = new float[count];
            for (int i = 0; i < count; i++)
            {
                var q = new Vector3((v[i].x - c.x) / ext.x, (v[i].y - c.y) / ext.y, (v[i].z - c.z) / ext.z);
                float len = q.magnitude;
                r[i] = len;
                float az = Mathf.Atan2(q.z, q.x) / (2f * Mathf.PI) + 0.5f;
                float el = len > 1e-5f ? Mathf.Clamp(q.y / len, -1f, 1f) * 0.5f + 0.5f : 0.5f;
                int k = Mathf.Min((int)(el * El), El - 1) * Az + Mathf.Min((int)(az * Az), Az - 1);
                bin[i] = k;
                if (len > shell[k]) shell[k] = len;
            }
            // a direction with few leaves takes most of its neighbours' shell (no bright core where a bin is empty)
            var smooth = new float[shell.Length];
            for (int e = 0; e < El; e++)
                for (int a = 0; a < Az; a++)
                {
                    float best = shell[e * Az + a];
                    for (int de = -1; de <= 1; de++)
                        for (int da = -1; da <= 1; da++)
                        {
                            int ee = Mathf.Clamp(e + de, 0, El - 1), aa = (a + da + Az) % Az;
                            best = Mathf.Max(best, shell[ee * Az + aa] * 0.85f);
                        }
                    smooth[e * Az + a] = Mathf.Max(best, 0.2f);
                }
            var depth = new Vector2[count];
            bool normals = n.Length == count;
            for (int i = 0; i < count; i++)
            {
                float d = Mathf.Clamp01(1f - r[i] / smooth[bin[i]]);
                // needle sprays are never as thin as a lit broad leaf (at depth 0 the near pines glowed pale grey)
                depth[i] = new Vector2(Mathf.Max(Mathf.Clamp01(d / 0.65f), needles ? 0.3f : 0f), 0f);
                if (normals)
                {
                    // the ellipsoid's outward normal at the vertex; the card's own normal turned to the outside first
                    var q = v[i] - c;
                    var outward = new Vector3(q.x / (ext.x * ext.x), q.y / (ext.y * ext.y), q.z / (ext.z * ext.z));
                    if (outward.sqrMagnitude < 1e-8f) outward = Vector3.up;
                    outward.Normalize();
                    var own = n[i];
                    if (Vector3.Dot(own, outward) < 0f) own = -own;
                    n[i] = Vector3.Lerp(own, outward, needles ? 0.35f : 0.6f).normalized;
                }
            }
            mesh.SetUVs(1, depth);
            if (normals)
                mesh.normals = n;
        }
        /// <summary>The same for the conifers' needle sprays.</summary>
        public const float NeedleScale = 1.8f;

        /// <summary>
        /// Every leaf card (vertices joined by triangles) scaled by <paramref name="factor"/> about its foot: the
        /// vertices lowest on the leaf (vertex alpha = height on the leaf, 0 at the stalk), so it stays on its twig.
        /// </summary>
        private static void EnlargeCards(Mesh mesh, float factor)
        {
            var v = mesh.vertices;
            var c = mesh.colors;
            var t = mesh.triangles;
            if (c.Length != v.Length)
                return;
            int count = v.Length;
            var parent = new int[count];
            for (int i = 0; i < count; i++) parent[i] = i;
            int Root(int i)
            {
                while (parent[i] != i) i = parent[i] = parent[parent[i]];
                return i;
            }
            for (int i = 0; i < t.Length; i += 3)
            {
                int r0 = Root(t[i]);
                parent[Root(t[i + 1])] = r0;
                parent[Root(t[i + 2])] = r0;
            }
            var low = new float[count];
            for (int i = 0; i < count; i++) low[i] = float.MaxValue;
            for (int i = 0; i < count; i++)
            {
                int r = Root(i);
                low[r] = Mathf.Min(low[r], c[i].a);
            }
            var foot = new Vector3[count];
            var feet = new int[count];
            for (int i = 0; i < count; i++)
            {
                int r = Root(i);
                if (c[i].a <= low[r] + 0.02f)
                {
                    foot[r] += v[i];
                    feet[r]++;
                }
            }
            for (int i = 0; i < count; i++)
            {
                int r = Root(i);
                var f = foot[r] / Mathf.Max(1, feet[r]);
                v[i] = f + (v[i] - f) * factor;
            }
            mesh.vertices = v;
            mesh.RecalculateBounds();
        }

        /// <summary>
        /// The leaf cards twice: the copy turned by the golden angle about the plant's axis and drawn a little in (so it
        /// stays inside the crown), its cards on other phases (another photographed leaf, their own flutter).
        /// </summary>
        private static Mesh Densify(Mesh source)
        {
            var v = source.vertices;
            var n = source.normals;
            var uv = source.uv;
            var c = source.colors;
            var t = source.triangles;
            int count = v.Length;
            var v2 = new Vector3[count * 2];
            var n2 = n.Length == count ? new Vector3[count * 2] : null;
            var uv2 = new Vector2[count * 2];
            var c2 = c.Length == count ? new Color[count * 2] : null;
            var turn = Quaternion.Euler(0f, 137.5f, 0f);
            for (int i = 0; i < count; i++)
            {
                v2[i] = v[i];
                var p = turn * v[i];
                v2[count + i] = new Vector3(p.x * 0.9f, p.y * 0.97f, p.z * 0.9f);
                if (n2 != null) { n2[i] = n[i]; n2[count + i] = turn * n[i]; }
                uv2[i] = uv2[count + i] = uv[i];
                if (c2 != null)
                {
                    c2[i] = c[i];
                    var k = c[i];
                    k.g = Mathf.Repeat(k.g + 0.37f, 1f);
                    c2[count + i] = k;
                }
            }
            var t2 = new int[t.Length * 2];
            for (int i = 0; i < t.Length; i++)
            {
                t2[i] = t[i];
                t2[t.Length + i] = t[i] + count;
            }
            var mesh = new Mesh { name = source.name + " (dense)", indexFormat = IndexFormat.UInt32 };
            mesh.vertices = v2;
            if (n2 != null) mesh.normals = n2;
            mesh.uv = uv2;
            if (c2 != null) mesh.colors = c2;
            mesh.triangles = t2;
            mesh.RecalculateBounds();
            Destroy(source);
            return mesh;
        }

        /// <summary>A stable pick from a list by place.</summary>
        private static int PickAt(Vector3 p, int count) =>
            count <= 1 ? 0 : (int)((uint)(Mathf.FloorToInt(p.x * 1.7f) * 73856093 ^ Mathf.FloorToInt(p.z * 1.3f) * 19349663) % (uint)count);

        /// <summary>The small plants: mesh, drawn up to (m, x FoliageRange), floating on the water.</summary>
        private static readonly (string Kind, float Range, bool Floating)[] SmallKinds =
        {
            ("reed", 260f, false), ("cattail", 200f, false), ("rush", 140f, false), ("iris", 120f, false), ("irisflower", 120f, false),
            ("flower", 80f, false), ("tuft", 90f, false), ("fern", 90f, false),
            ("lilypad", 160f, true), ("pondweed", 120f, true), ("lilyflower", 160f, true), ("yellowlily", 160f, true),
            ("stem", 300f, false),
        };
        /// <summary>
        /// The common reed clump (tools/assets/common_reed.py -> assets/models/plants/common_reed.glb): one clump of
        /// jointed culms with leaves and plumes in three levels (ReedNear/ReedMid/ReedFar), vertex-coloured and drawn on
        /// FS/Plant; without the model the built three-blade reed stays.
        /// </summary>
        private static int BankGroup => RockGroup + RockIds.Length;
        private static readonly string[] BankNames = { "Sedge", "Umbels", "LeafFall" };
        private static readonly Mesh?[] BankMeshes = new Mesh?[3];
        private const string ReedModelId = "plants/common_reed";

        // Use the same mid-density stems for the entire draw range. The studio can inspect all three.


        /// <summary>How far the reed sways (FS/Plant's _Sway): tall culms bend further than the small plants.</summary>
        private const float ReedSway = 1.7f;

        private static (Mesh Near, Mesh Mid, Mesh Far)? _reedModel;
        private static bool _reedTried;

        /// <summary>The reed model's three levels, or null (model missing).</summary>
        private static (Mesh Near, Mesh Mid, Mesh Far)? ReedModel()
        {
            if (_reedTried)
                return _reedModel;
            _reedTried = true;
            if (Environment.GetEnvironmentVariable("FISHSIM_NO_REED_MODEL") == "1")
                return null;   // the smoke test's "before" pictures: the built reeds
            var model = ModelLibrary.Spawn(ReedModelId);
            if (model == null)
                return null;
            Mesh? near = null, mid = null, far = null;
            foreach (var mf in model.GetComponentsInChildren<MeshFilter>(true))
                switch (mf.name)
                {
                    case "ReedNear": near = mf.sharedMesh; break;
                    case "ReedMid": mid = mf.sharedMesh; break;
                    case "ReedFar": far = mf.sharedMesh; break;
                }
            model.SetActive(false);
            Destroy(model);
            if (near != null && mid != null && far != null)
                _reedModel = (near, mid, far);
            else
                Debug.LogWarning($"{ReedModelId}: ReedNear/ReedMid/ReedFar missing, built reeds used");
            return _reedModel;
        }

        /// <summary>The reed model's levels and material, for the smoke test's studio shot.</summary>
        internal static (Mesh Near, Mesh Mid, Mesh Far)? ReedLevels => ReedModel();
        internal Material ReedMat => ReedMaterial();

        /// <summary>Where the reed clumps stand (the smoke test looks at the one nearest the start).</summary>
        internal readonly List<Vector3> ReedSpots = new();

        /// <summary>Set on the main thread before Place runs on a worker: the shore reeds are the model.</summary>
        private static bool _reedModelled;

        private const int Reed = 15, Cattail = 16, Rush = 17, Iris = 18, IrisFlower = 19, Flower = 20, Tuft = 21, Fern = 22,
            LilyPad = 23, Pondweed = 24, LilyFlower = 25, YellowLily = 26, Stem = 27;

        private sealed class Batch
        {
            public Mesh Near = null!;
            public Mesh? Far;
            public Material Mat = null!;
            public Bounds Box;
            public float Range, MaxRange;
            /// <summary>Cells wholly nearer than this are not drawn (the horizon crowns start where the far ones end).</summary>
            public float MinRange;
            /// <summary>A middle level drawn from Range to MidRange (then Far), or null.</summary>
            public Mesh? Mid;
            public float MidRange;
            public bool CloseModel;
            public bool Shadows;
            /// <summary>1 = the stands round the map (<see cref="DebugSkip"/>).</summary>
            public int Tag;
            /// <summary>A thinner copy of <see cref="Near"/> that casts the shadows in its place (null = Near casts).</summary>
            public Mesh? ShadowNear;
            /// <summary>A thinner copy of <see cref="Near"/> drawn in the lake's mirror in its place (null = Near).</summary>
            public Mesh? MirrorNear;
            public readonly List<Matrix4x4[]> Chunks = new();
            public readonly List<int> Counts = new();
            public readonly List<MaterialPropertyBlock> Props = new();
            /// <summary>The far group this cell belongs to (null = always drawn on its own).</summary>
            public FarGroup? Group;
        }

        /// <summary>
        /// Neighbouring cells of one AddCells call (same meshes, material and ranges) joined for the far level: while
        /// every cell of the group is past its near (and middle) range and within its far range, the whole group is one
        /// set of instanced draws instead of one per 64 m cell (the water view on High: hundreds of DrawMeshInstanced
        /// calls per camera and pass, ~8 ms of the render thread). The cells' own choices are kept exactly: the group
        /// draws only when each of its cells would draw its far mesh, else the cells draw themselves.
        /// </summary>
        private sealed class FarGroup
        {
            public Mesh Far = null!;
            public Material Mat = null!;
            public Bounds Box;
            public float Range, MidRange, MaxRange, MinRange;
            public bool HasMid;
            public int Tag;
            public bool Active;
            public readonly List<Batch> Members = new();
            public readonly List<Matrix4x4[]> Chunks = new();
            public readonly List<int> Counts = new();
            public readonly List<MaterialPropertyBlock> Props = new();
        }

        /// <summary>Far cells drawn as groups (<see cref="FarGroup"/>); the smoke's A/B turns it off to measure it.</summary>
        internal static bool MergeFar = Environment.GetEnvironmentVariable("FISHSIM_FOREST_MERGE") != "0";

        private readonly List<Batch> _batches = new();
        private readonly List<FarGroup> _farGroups = new();
        /// <summary>
        /// The horizon crowns' layer (the stands round the map and the map trees' horizon crowns): like the backdrop's,
        /// not cut by the camera's view distance (Settings.Apply), and left out of the water's planar mirror (WaterLook):
        /// a second render of ~80 000 cards for a reflection the ripples blur cost ~2 ms of GPU on High.
        /// </summary>
        public const int HorizonLayer = 26;
        /// <summary>Smoke: batches whose <see cref="Batch.Tag"/> bit is set here are not drawn (what the far forest costs).</summary>
        public static int DebugSkip;
        /// <summary>Smoke (perfhd): the meadow grass is not drawn (what it costs).</summary>
        internal static bool DebugNoGrass;
        /// <summary>Smoke (perfhd): what parts of the forest cost: no far-level cells, no close plant models, no tree
        /// shadows, or the forest drawn only into the player's camera (not the lake's mirror).</summary>
        internal static bool DebugNoFar, DebugNoModels, DebugNoShadows, DebugMainOnly;

        /// <summary>Smoke (perfhd round 3): batches whose "mesh/material[/model]" contains this cast no shadows.</summary>
        internal static string? DebugNoShadowKey;
        internal readonly Dictionary<string, Vector3> ShowcaseTrees = new();

        /// <summary>A few of the biggest slope rocks inside the map, for the smoke test's views.</summary>
        internal readonly List<Vector3> ShowcaseRocks = new();

        /// <summary>Batches of close models drawn since the last read (the smoke test checks the plant models show).</summary>
        internal static int CloseDrawn;

        /// <summary>For the smoke test: only the close plant models drawn (the built trees and crowns hidden).</summary>
        internal static bool OnlyModels;
        /// <summary>For the smoke test: cells further than this cast no shadows (metres; null = <see cref="ShadowReach"/>).</summary>
        internal static float? ShadowReachForTest;

        /// <summary>
        /// Trees and shrubs cast shadows only this near (cells by their nearest point): beyond about half the shadow
        /// distance their shadows were 4-5 ms of the land view on High (every crown into each of the four cascades) and
        /// hardly show in the forest's own shade.
        /// </summary>
        private static float ShadowReach => ShadowReachForTest ?? QualitySettings.shadowDistance * 0.55f;
        private static readonly int TreeShadowReachId = Shader.PropertyToID("_TreeShadowReach");
        /// <summary>For the smoke test: instances and triangles drawn per mesh/material/near-far (null = not counted).</summary>
        internal static Dictionary<string, (long Instances, long Triangles, bool Shadows)>? Stats;
        /// <summary>For the smoke test: DrawMeshInstanced calls (each one per camera and pass) while <see cref="Stats"/> counts.</summary>
        internal static int StatsCalls, StatsBatches;
        /// <summary>For the smoke test: DrawMeshInstanced calls by the same keys as <see cref="Stats"/>.</summary>
        internal static Dictionary<string, int>? StatsCallsBy;
        private readonly Plane[] _planes = new Plane[6];
        private Camera? _mainCamera;
        private Lake _lake = null!;
        private Material? _foliage, _needles, _rock, _grassMat;
        private readonly Dictionary<(string Kind, int Limit), Material> _bark = new();

        // the meadow field
        private readonly List<Batch> _grassCells = new();
        private readonly List<Batch> _bladeCells = new();
        private Task<(List<Matrix4x4> M, List<Vector4> C)>? _grassJob;
        private Vector2 _grassCentre = new(1e9f, 1e9f);
        private Mesh? _cards, _bladeMesh;

        public bool Ready { get; private set; }

        /// <summary>The lily and pondweed patches (x, z, radius): cover for the fish.</summary>
        public static List<(float X, float Z, float Radius)> WeedBeds { get; } = new();

        /// <summary>The sunken wood spots (x, z, radius): snags for lures and fish.</summary>
        public static List<(float X, float Z, float Radius)> SunkenWood { get; } = new();

        public static float FoliageRange => Settings.Plants switch { 0 => 0.45f, 1 => 0.65f, 2 => 0.85f, _ => 1f };
        public static float GrassRadius => Settings.Plants switch { 0 => 0f, 1 => 18f, 2 => 28f, _ => 40f } * (Settings.View switch { 0 => 0.75f, 1 => 1f, _ => 1.2f });
        public static float ViewFactor => Settings.View switch { 0 => 0.6f, 1 => 0.85f, _ => 1.1f };

        // ---------------------------------------------------------------- building
        private readonly struct Item
        {
            public readonly int Group;
            public readonly Matrix4x4 M;
            public readonly Vector4 Tint;
            public Item(int group, Matrix4x4 m, Vector4 tint) { Group = group; M = m; Tint = tint; }
        }

        public System.Collections.IEnumerator Build(Lake lake, List<(Vector3 At, float Radius)> solids)
        {
            Ready = false;
            Clear();
            ShowcaseTrees.Clear();
            _lake = lake;
            foreach (var kind in Kinds)
                Plants.Get(kind);   // meshes are made on the main thread; the worker only reads their lifts
            yield return ModelLibrary.Preload(TreeIds);
            yield return ModelLibrary.Preload(PlantIds);
            yield return ModelLibrary.Preload(RockIds);
            yield return ModelLibrary.Preload(new[] { ReedModelId, "plants/bank" });
            if (BankMeshes[0] == null && ModelLibrary.Spawn("plants/bank") is { } bank)
            {
                foreach (var filter in bank.GetComponentsInChildren<MeshFilter>(true))
                {
                    int index = Array.IndexOf(BankNames, filter.name);
                    if (index >= 0) BankMeshes[index] = filter.sharedMesh;
                }
                bank.SetActive(false);
                Destroy(bank);
            }
            _reedModelled = ReedModel() != null;
            WeedBeds.Clear();
            SunkenWood.Clear();
            foreach (var (kind, _, _) in SmallKinds)
                Plants.SmallPlant(kind);
            var job = Task.Run(() => Place(lake));
            while (!job.IsCompleted)
                yield return null;
            if (job.Exception != null)
                throw job.Exception;
            var (items, trunkSolids) = job.Result;
            solids.AddRange(trunkSolids);

            // groups: 0..4 trunks, 5..9 crowns, 10 bush, 11 hazel, 12..14 boulders
            var groups = new List<Item>[BankGroup + BankNames.Length];
            for (int g = 0; g < groups.Length; g++)
                groups[g] = new List<Item>();
            ShowcaseRocks.Clear();
            ReedSpots.Clear();
            foreach (var it in items)
            {
                groups[it.Group].Add(it);
                var at = (Vector3)it.M.GetColumn(3);
                if (it.Group == Reed)
                    ReedSpots.Add(at);
                if (it.Group >= RockGroup && it.Group < BankGroup && ShowcaseRocks.Count < 4 && it.M.lossyScale.x > 1.5f && lake.PlayDistance(at.x, at.z) < -8f && lake.ForestDensity(at.x, at.z) < -0.1f)
                    ShowcaseRocks.Add(at);
            }
            for (int k = 0; k < Kinds.Length; k++)
            {
                var near = Plants.Get(Kinds[k]);
                var far = Plants.GetFar(Kinds[k]);
                float range = Mathf.Min(TreeNearRange * FoliageRange * ViewFactor, Mathf.Max(45f,ShadowReach));
                var trunks = groups[k];
                var crowns = groups[5 + k];
                var crownMat = near.Needles ? NeedleMaterial() : LeafMaterial();
                var variants = new List<List<(Mesh Mesh, Material Material)>>();
                foreach (var v in PlantVariants[k])
                    if (Plant(v) is { } parts)
                        variants.Add(parts);
                (Mesh Mesh, Material Material) tree = default;
                if (near.Trunk != null && trunks.Count == crowns.Count && (variants.Count > 0 || TryTreeModel(Kinds[k], out tree)))
                {
                    var models = new List<Item>();
                    var remainingTrunks = new List<Item>();
                    var remainingCrowns = new List<Item>();
                    for (int i = 0; i < trunks.Count; i++)
                    {
                        var trunk = trunks[i];
                        var p = (Vector3)trunk.M.GetColumn(3);
                        if (lake.InsideMetres(p.x, p.z) >= -45f)
                        {
                            var m = trunk.M;
                            p.y -= near.TrunkLift * m.lossyScale.y;
                            for (int axis = 0; axis < 3; axis++)
                                m.SetColumn(axis, m.GetColumn(axis) * ModelHeights[k]);
                            m.SetColumn(3, new Vector4(p.x, p.y, p.z, 1f));
                            models.Add(new Item(k, m, Vector4.one));
                            if (!ShowcaseTrees.TryGetValue(Kinds[k], out var sample) || p.sqrMagnitude < sample.sqrMagnitude)
                                ShowcaseTrees[Kinds[k]] = p;

                        }
                        else
                        {
                            remainingTrunks.Add(trunk);
                            remainingCrowns.Add(crowns[i]);
                        }
                    }
                    trunks = remainingTrunks;
                    crowns = remainingCrowns;
                    // Budget once by *site*, never by camera. Walking back cannot reassign any tree.
                    if (variants.Count == 0) variants.Add(new List<(Mesh,Material)> { tree });
                    var sites = new List<Item>[variants.Count,3];
                    for (int v=0;v<variants.Count;v++)
                        for(int zone=0;zone<3;zone++) sites[v,zone]=new List<Item>();
                    foreach (var it in models)
                    {
                        Vector3 p=it.M.GetColumn(3);
                        bool accessible=lake.InReach(p.x,p.z);
                        int zone=accessible ? 0 : lake.InsideMetres(p.x,p.z)>-19f ? 1 : 2;
                        sites[PickAt(p,variants.Count),zone].Add(it);
                    }
                    for(int v=0;v<variants.Count;v++)
                        for(int zone=0;zone<3;zone++)
                        {
                            var list=sites[v,zone];
                            if(list.Count==0) continue;
                            foreach(var (source,mat) in variants[v])
                            {
                                Mesh mesh=SiteMesh(source,zone);
                                AddCells(list,mesh,mesh,mat,range,FarTreeRange,true,TreeModelCell,closeModel:true);
                            }
                        }
                    Debug.Log($"TREE {Kinds[k]}: {models.Count} close-range placements, first scale {(models.Count > 0 ? models[0].M.lossyScale : Vector3.zero)}, near trunk lift {near.TrunkLift}");
                }
                // Permanent background belt. The same geometry is also used for grouped draws.
                if (near.Trunk != null)
                {
                    var pole=far.Trunk ?? near.Trunk;
                    AddCells(trunks,pole,pole,BarkMaterial(Kinds[k]),range,FarTrunkRange,true);
                }
                AddCells(crowns,far.Crown,far.Crown,crownMat,range,HorizonRange,true);
                yield return null;
            }
            FarForest(lake);
            yield return null;
            // Keep each shrub on its original mesh through the full vegetation range.
            var bushModels = new List<List<(Mesh Mesh, Material Material)>>();
            foreach (var v in BushVariants)
                if (Plant(v) is { } parts)
                    bushModels.Add(parts);
            var hazelModel = Plant("hazel");
            foreach (var (g, models, crownLift, height) in new[] { (10, bushModels, 0f, 2.1f), (11, hazelModel != null ? new List<List<(Mesh, Material)>> { hazelModel } : new List<List<(Mesh, Material)>>(), 0.55f, 2.6f) })
            {
                var rest = groups[g];
                if (models.Count > 0)
                {
                    var keep = new List<Item>();
                    var placed = new List<Item>[models.Count];
                    for (int v = 0; v < models.Count; v++) placed[v] = new List<Item>();
                    for (int i = 0; i < rest.Count; i++)
                    {
                        var it = rest[i];
                        var p = (Vector3)it.M.GetColumn(3);
                        if (i % 2 == 0)
                        {
                            float sc = it.M.lossyScale.y;
                            p.y -= crownLift * sc;                     // the crown's middle -> the shrub's foot
                            var rot = Quaternion.Euler(0f, (p.x * 37f + p.z * 53f) % 360f, 0f);
                            placed[PickAt(p, models.Count)].Add(new Item(g, Matrix4x4.TRS(p, rot, Vector3.one * height * Mathf.Clamp(sc, 0.7f, 1.4f)), Vector4.one));
                        }
                        keep.Add(it);
                    }
                    for (int v = 0; v < models.Count; v++)
                        foreach (var (mesh, mat) in models[v])
                            AddCells(placed[v], SiteMesh(mesh,1), null, mat, 220f * FoliageRange, 0f, true, TreeModelCell, closeModel:true);
                    var others = new List<Item>();
                    for (int i = 1; i < keep.Count; i+=2) others.Add(keep[i]);
                    rest = others;
                }
                AddCells(rest, Plants.Get(g == 10 ? "bush" : "hazel").Crown, null, LeafMaterial(), 220f * FoliageRange, 0f, true);
            }
            for (int v = 0; v < 3; v++)
                AddCells(groups[12 + v], Plants.Boulder(v), null, RockMaterial(), 900f, 0f, true,
                    LegacyMeadow ? Cell : 128f);
            // the photographed rocks on the slopes
            int rockCount = 0;
            for (int v = 0; v < RockIds.Length; v++)
                if (groups[RockGroup + v].Count > 0 && RockModel(RockIds[v]) is { } rm)
                {
                    AddCells(groups[RockGroup + v], rm.Mesh, null, rm.Material, 190f * Mathf.Max(FoliageRange, 0.6f) * ViewFactor, 0f, true, 32f);
                    rockCount += groups[RockGroup + v].Count;
                }
            for (int i = 0; i < BankNames.Length; i++)
                if (BankMeshes[i] is { } mesh)
                {
                    var pack = groups[BankGroup + i];
                    AddCells(pack, mesh, null, PlantMaterial(false), (i == 2 ? 18f : 48f) * FoliageRange, 0f, false, 12f);
                    Debug.Log($"BANK {BankNames[i]}: {pack.Count} groups");
                }
            Debug.Log($"ROCKS on the slopes: {rockCount}");
            for (int k = 0; k < SmallKinds.Length; k++)
            {
                var (kind, range, floating) = SmallKinds[k];
                if (15 + k == Reed && _reedModelled && ReedModel() is { } reed)
                {
                    AddCells(groups[Reed], reed.Mid, null, ReedMaterial(), range * FoliageRange, 0f, false, 8f);
                    continue;
                }
                AddCells(groups[15 + k], Plants.SmallPlant(kind), null, PlantMaterial(floating), range * FoliageRange, 0f, false, 48f);
            }
            Ready = true;
        }

        private void Clear()
        {
            _batches.Clear();
            _farGroups.Clear();
            _grassCells.Clear();
            _bladeCells.Clear();
            _grassJob = null;
            _grassCentre = new Vector2(1e9f, 1e9f);
        }

        private static bool TryTreeModel(string kind, out (Mesh Mesh, Material Material) tree)
        {
            if (TreeModels.TryGetValue(kind, out tree))
                return true;
            var model = ModelLibrary.Spawn("trees/" + kind);
            if (model == null)
                return false;
            var mesh = model.GetComponentInChildren<MeshFilter>();
            var renderer = mesh != null ? mesh.GetComponent<MeshRenderer>() : null;
            if (mesh != null && mesh.sharedMesh != null && renderer != null && renderer.sharedMaterial != null)
            {
                var material = new Material(renderer.sharedMaterial) { enableInstancing = true };
                tree = TreeModels[kind] = (mesh.sharedMesh, material);
            }
            model.SetActive(false);
            Destroy(model);
            return tree.Mesh != null;
        }

        /// <summary>
        /// The forest beyond the map's rim (the user: no trees in the distance): a tree on every stand of the backdrop's
        /// wooded land as a horizon crown (four big cards, no shadow; they stand behind the map's own rim forest), in
        /// 1 km cells (few draw calls); fewer and bigger past 300 m and 1.5 km, fewer on the lower plant settings.
        /// </summary>

        private void FarForest(Lake lake)
        {
            if (FarStands.Count == 0)
                return;
            var loc = lake.Location;
            var weights = new float[Kinds.Length];
            for (int k = 0; k < Kinds.Length; k++)
                weights[k] = Kinds[k] switch
                {
                    "spruce" => loc.TreeShare("spruce") + 0.35f,
                    "pine" => loc.TreeShare("pine") + 0.2f,
                    "birch" => loc.TreeShare("birch") + 0.1f,
                    "oak" => loc.TreeShare("oak") * 0.6f + 0.04f,
                    _ => 0f,
                };
            float total = 0f;
            foreach (var w in weights) total += w;
            var rng = new Random(lake.Seed * 31 + 7);
            var horizons = new List<Item>[Kinds.Length];
            for (int k = 0; k < Kinds.Length; k++)
                horizons[k] = new List<Item>();
            float reach = HorizonRange * 0.8f;
            float share = Settings.Plants switch { 0 => 0.35f, 1 => 0.5f, 2 => 0.75f, _ => 1f };
            foreach (var st in FarStands)
            {
                float pick = st.w * total, s = R(rng, 0.9f, 1.7f), yaw = R(rng, 0f, 360f), tint = R(rng, -0.07f, 0.05f), keep = (float)rng.NextDouble();
                float ox = Mathf.Max(lake.XMin - st.x, st.x - lake.XMax, 0f), oz = Mathf.Max(lake.ZMin - st.z, st.z - lake.ZMax, 0f);
                float outside = Mathf.Sqrt(ox * ox + oz * oz);
                // fewer and bigger far off (the haze hides them), fewer on the lower plant settings
                float thin = outside > 1500f ? 0.72f : outside > 300f ? 0.89f : 1f;
                // The distant stands are outside the playable rectangle. Retain the
                // shoreline silhouettes, progressively consolidate subpixel crowns inland.
                float cover=LegacyMeadow ? 1f : Mathf.Lerp(1f,Settings.Plants<2 ? .42f : .58f,
                    Mathf.SmoothStep(0f,1f,Mathf.InverseLerp(180f,1500f,outside)));
                if (outside > reach || keep > share * thin * cover)
                    continue;
                s *= outside > 1500f ? 1.22f : outside > 300f ? 1.13f : 1f;
                int k = 0;
                for (; k < Kinds.Length - 1; k++)
                {
                    pick -= weights[k];
                    if (pick < 0f) break;
                }
                if (weights[k] <= 0f)
                    continue;
                s *= 1f + 0.26f * Mathf.Clamp01((outside - 500f) / 2500f);
                var meshes = Plants.Get(Kinds[k]);
                var rot = Quaternion.Euler(0f, yaw, 0f);
                var pos = new Vector3(st.x, st.y - 0.4f * s, st.z);
                var leaf = LeafTint(CrownColor(Kinds[k]), tint);
                var crown = Matrix4x4.TRS(pos + Vector3.up * meshes.CrownLift * s, rot, Vector3.one * s);
                leaf.w = 3f;   // FS/Foliage: a stand's horizon crown, at any distance
                float spread=1f/Mathf.Sqrt(cover);
                crown.SetColumn(0,crown.GetColumn(0)*spread);
                crown.SetColumn(2,crown.GetColumn(2)*spread);
                horizons[k].Add(new Item(5 + k, crown, leaf));
            }
            int count = 0;
            for (int k = 0; k < Kinds.Length; k++)
            {
                if (horizons[k].Count == 0)
                    continue;
                var mat = Plants.Get(Kinds[k]).Needles ? NeedleMaterial() : LeafMaterial();
                AddCells(horizons[k], Plants.GetHorizon(Kinds[k]), Plants.GetHorizon(Kinds[k]), mat, 0f, HorizonRange, false, 512f, tag: 1);
                count += horizons[k].Count;
            }
            Debug.Log($"FOREST far stands: {count} trees on the land round the map (of {FarStands.Count} stands)");
        }

        private void AddCells(List<Item> items, Mesh near, Mesh? far, Material mat, float range, float maxRange,
            bool shadows, float cellSize = Cell, bool closeModel = false, Mesh? mid = null, float midRange = 0f,
            float minRange = 0f, int tag = 0)
        {
            float Cell = cellSize;
            var cells = new Dictionary<(int, int), List<Item>>();
            foreach (var it in items)
            {
                var p = it.M.GetColumn(3);
                var key = (Mathf.FloorToInt(p.x / Cell), Mathf.FloorToInt(p.z / Cell));
                if (!cells.TryGetValue(key, out var list))
                    cells[key] = list = new List<Item>();
                list.Add(it);
            }
            // far groups: factor x factor cells (at least ~128 m across), only for cells that have a far level of their own
            bool grouped = far != null && Cell < 512f && maxRange > range;
            // Smaller groups on detailed trees keep off-screen stands out of the depth and colour passes.
            int factor = closeModel ? 3 : Mathf.Max(2, Mathf.CeilToInt(128f / Cell));
            var groupItems = grouped ? new Dictionary<(int, int), (FarGroup G, List<Item> Items)>() : null;
            foreach (var (key, list) in cells)
            {
                var b = new Batch { Near = near, Far = far, Mat = mat, Range = range, MaxRange = far == null ? range : maxRange, Mid = mid, MidRange = midRange,
                    Shadows = shadows, CloseModel = closeModel, MinRange = minRange, Tag = tag,
                    ShadowNear = closeModel && shadows ? ShadowProxy(near) : null,
                    MirrorNear = closeModel ? MirrorProxy(near) : null };
                Fill(b, list);
                _batches.Add(b);
                if (groupItems == null)
                    continue;
                var gk = (FloorDiv(key.Item1, factor), FloorDiv(key.Item2, factor));
                if (!groupItems.TryGetValue(gk, out var entry))
                {
                    entry = (new FarGroup { Far = far!, Mat = mat, Range = range, MidRange = mid != null ? midRange : 0f, HasMid = mid != null,
                        MaxRange = maxRange, MinRange = minRange, Tag = tag, Box = b.Box }, new List<Item>());
                    groupItems[gk] = entry;
                }
                entry.G.Members.Add(b);
                entry.G.Box.Encapsulate(b.Box);
                entry.Items.AddRange(list);
                b.Group = entry.G;
            }
            if (groupItems != null)
                foreach (var (g, items2) in groupItems.Values)
                {
                    if (g.Members.Count < 2)
                    {
                        foreach (var m in g.Members)
                            m.Group = null;
                        continue;
                    }
                    for (int start = 0; start < items2.Count; start += 1023)
                    {
                        int n = Mathf.Min(1023, items2.Count - start);
                        var m = new Matrix4x4[n];
                        var tints = new Vector4[n];
                        for (int i = 0; i < n; i++)
                        {
                            m[i] = items2[start + i].M;
                            tints[i] = items2[start + i].Tint;
                        }
                        var props = new MaterialPropertyBlock();
                        props.SetVectorArray("_Tint", tints);
                        g.Chunks.Add(m);
                        g.Counts.Add(n);
                        g.Props.Add(props);
                    }
                    _farGroups.Add(g);
                }
        }

        private static int FloorDiv(int a, int b) => a >= 0 ? a / b : -((-a + b - 1) / b);

        /// <summary>
        /// Whether every cell of <paramref name="g"/> would now draw its far mesh (past the near and middle ranges,
        /// within the visible range): the group then draws them
        /// all at once. Members whose own box is wholly inside the group's: the group's nearest and farthest points
        /// bound every member's distance.
        /// </summary>
        private static bool AllFar(FarGroup g, Vector3 eye)
        {
            float dmin = Mathf.Sqrt(g.Box.SqrDistance(eye));
            if (dmin < g.Range || g.HasMid && dmin < g.MidRange || dmin < g.MinRange)
                return false;
            var c = g.Box.center;
            var e = g.Box.extents;
            var far = new Vector3(Mathf.Abs(eye.x - c.x) + e.x, Mathf.Abs(eye.y - c.y) + e.y, Mathf.Abs(eye.z - c.z) + e.z);
            if (far.magnitude >= g.MaxRange)
                return false;
            return true;
        }

        private static void Fill(Batch b, List<Item> list)
        {
            bool first = true;
            float reach = Mathf.Max(b.Near.bounds.extents.magnitude, b.Far != null ? b.Far.bounds.extents.magnitude : 0f);
            if (b.Mid != null)
                reach = Mathf.Max(reach, b.Mid.bounds.extents.magnitude);

            for (int start = 0; start < list.Count; start += 1023)
            {
                int n = Mathf.Min(1023, list.Count - start);
                var m = new Matrix4x4[n];
                var tints = new Vector4[n];
                for (int i = 0; i < n; i++)
                {
                    var it = list[start + i];
                    m[i] = it.M;
                    tints[i] = it.Tint;
                    var p = (Vector3)it.M.GetColumn(3);
                    float s = it.M.lossyScale.magnitude * 0.6f * reach;
                    var bb = new Bounds(p, Vector3.one * s * 2f);
                    if (b.CloseModel)
                    {
                        var local=b.Near.bounds;
                        var scale=it.M.lossyScale;
                        float lateral=new Vector2(local.extents.x*scale.x,local.extents.z*scale.z).magnitude;
                        bb=new Bounds(it.M.MultiplyPoint3x4(local.center),new Vector3(lateral,local.extents.y*scale.y,lateral)*2f+Vector3.one*1.2f);
                    }
                    if (first) { b.Box = bb; first = false; } else b.Box.Encapsulate(bb);
                }
                var props = new MaterialPropertyBlock();
                props.SetVectorArray("_Tint", tints);
                b.Chunks.Add(m);
                b.Counts.Add(n);
                b.Props.Add(props);
            }
        }

        private static Vector4 Tint(Color c, float t) => new(c.r + t, c.g + t, c.b + t, 1f);

        private static readonly Dictionary<Mesh, Mesh?> ShadowProxies = new();
        private static readonly Dictionary<Mesh, Mesh?> MirrorProxies = new();

        /// <summary>
        /// The layers of the close models' mirror copies: <see cref="NoMirrorLayer"/> holds what the lake's mirror leaves
        /// out (the full model), <see cref="MirrorOnlyLayer"/> what only the mirror draws (its thinner copy); the world's
        /// cameras leave the second out (HdLook.Camera), the mirror the first (WaterLook).
        /// </summary>
        public const int NoMirrorLayer = 25, MirrorOnlyLayer = 24;

        /// <summary>Close tree models drawn in the lake's mirror from a thinner copy (<see cref="MirrorProxy"/>);
        /// FISHSIM_MIRROR_LITE=0 and the smoke's A/B draw the full model there too.</summary>
        internal static bool MirrorLite = Environment.GetEnvironmentVariable("FISHSIM_MIRROR_LITE") != "0";

        /// <summary>Share of a tree model's small pieces drawn in the mirror, and how much each grows.</summary>
        private const float MirrorKeep = 0.5f, MirrorGrow = 1.4f;

        /// <summary>The close tree model as the lake's mirror draws it: half its leaf cards (each grown to cover about
        /// as much) and the wood whole; the reflection is broken up by the waves and seen through the water's tint.</summary>
        private static Mesh? MirrorProxy(Mesh source)
        {
            if (MirrorProxies.TryGetValue(source, out var cached))
                return cached;
            var proxy = Thinned(source, MirrorKeep, MirrorGrow, " (mirror)", keepBig: true);
            MirrorProxies[source] = proxy;
            return proxy;
        }

        /// <summary>Share of a tree model's small pieces (leaf cards and twigs) that cast shadows, and how much each grows.</summary>
        private const float ProxyKeep = 0.35f, ProxyGrow = 1.6f;

        /// <summary>
        /// The tree model's shadow caster: about a third of its small pieces (the leaf cards: connected triangles under
        /// 200), each grown about its middle to cover about as much, and every bigger piece (trunk, boughs) whole. The
        /// close tree models (pine 48 k leaf triangles) drawn into all four cascades were the land view's largest
        /// cost; null for a model too small to bother.
        /// </summary>
        private static Mesh? ShadowProxy(Mesh source)
        {
            if (ShadowProxies.TryGetValue(source, out var cached))
                return cached;
            var proxy = Thinned(source, ProxyKeep, ProxyGrow, " (shadow)", keepBig: true);
            ShadowProxies[source] = proxy;
            return proxy;
        }

        /// <summary>A copy of a model with a share (keep) of its small pieces (connected triangles under 200: the leaf
        /// cards, twigs), each grown about its middle, and every bigger piece whole; null for a model under 8000 triangles.</summary>
        private static readonly HashSet<Mesh> LeafParts = new();
        private static readonly Dictionary<(Mesh,int),Mesh> SiteMeshes = new();

        // Leaf cards are disconnected components. Keep whole sprays and compensate coverage.
        // On bark, weld the original triangles on a small object-space grid instead of dropping
        // random pieces (which would cut holes in trunks). All instances share the result.
        private static Mesh SiteMesh(Mesh source,int zone)
        {
            if((zone==0 && !LeafParts.Contains(source)) || !source.isReadable || source.subMeshCount!=1) return source;
            if(SiteMeshes.TryGetValue((source,zone),out var cached)) return cached;
            Mesh result;
            if(LeafParts.Contains(source))
                result=Thinned(source,zone==0 ? .54f : zone==1 ? .115f : .035f,zone==0 ? 1.22f : zone==1 ? 1.86f : 2.85f," (grove "+zone+")",true) ?? source;
            else
            {
                var verts=source.vertices;
                var tris=source.triangles;
                var grid=new Dictionary<Vector3Int,int>();
                int[] remap=new int[verts.Length];
                float cells=zone==1?68f:34f;
                for(int v=0;v<verts.Length;v++)
                {
                    var key=Vector3Int.RoundToInt(verts[v]*cells);
                    if(!grid.TryGetValue(key,out var first)) grid[key]=first=v;
                    remap[v]=first;
                }
                var kept=new List<int>();
                for(int i=0;i<tris.Length;i+=3)
                {
                    int a=remap[tris[i]],b=remap[tris[i+1]],c=remap[tris[i+2]];
                    if(a==b || b==c || c==a) continue;
                    kept.Add(a);kept.Add(b);kept.Add(c);
                }
                if(kept.Count==0) return source;
                result=Instantiate(source);
                result.name=source.name+" (grove "+zone+")";
                result.SetTriangles(kept,0,false);
            }
            return SiteMeshes[(source,zone)]=result;
        }

        private static Mesh? Thinned(Mesh source, float keep, float grow, string suffix, bool keepBig)
        {
            Mesh? proxy = null;
            if (source.isReadable && source.subMeshCount == 1 && source.GetIndexCount(0) / 3 > 8000)
            {
                var tris = source.triangles;
                var verts = source.vertices;
                var parent = new int[verts.Length];
                for (int i = 0; i < parent.Length; i++) parent[i] = i;
                int Find(int x)
                {
                    while (parent[x] != x) x = parent[x] = parent[parent[x]];
                    return x;
                }
                for (int t = 0; t < tris.Length; t += 3)
                {
                    int a = Find(tris[t]), b = Find(tris[t + 1]);
                    parent[b] = a;
                    int c = Find(tris[t + 2]);
                    parent[c] = Find(a);
                }
                var count = new int[verts.Length];
                var centre = new Vector3[verts.Length];
                var members = new int[verts.Length];
                for (int t = 0; t < tris.Length; t += 3)
                    count[Find(tris[t])]++;
                for (int v = 0; v < verts.Length; v++)
                {
                    int r = Find(v);
                    centre[r] += verts[v];
                    members[r]++;
                }
                bool Small(int r) => count[r] <= 200;
                bool Keep(int r) => (!Small(r) && keepBig) || Small(r) && (uint)r * 2654435761u % 1000u < keep * 1000f;
                var kept = new List<int>(tris.Length / 2);
                for (int t = 0; t < tris.Length; t += 3)
                    if (Keep(Find(tris[t])))
                    {
                        kept.Add(tris[t]); kept.Add(tris[t + 1]); kept.Add(tris[t + 2]);
                    }
                var grown = new Vector3[verts.Length];
                for (int v = 0; v < verts.Length; v++)
                {
                    int r = Find(v);
                    if (count[r] == 0 || !Small(r))
                    {
                        grown[v] = verts[v];
                        continue;
                    }
                    var mid = centre[r] / members[r];
                    grown[v] = mid + (verts[v] - mid) * grow;
                }
                proxy = UnityEngine.Object.Instantiate(source);
                proxy.name = source.name + suffix;
                proxy.SetVertices(grown);
                proxy.SetTriangles(kept, 0, true);
                Debug.Log($"TREE{suffix} proxy {source.name}: {tris.Length / 3} -> {kept.Count / 3} triangles");
            }
            return proxy;
        }

        /// <summary>
        /// A boulder's colour: the grey is meant in sRGB (0.38-0.56 is an ordinary weathered rock), the shader multiplies
        /// it in linear light, so it goes in linearised (passed as linear, 0.45 read as a 70 % white: the boulders by the
        /// shores and on the hilltops shone white in the sun).
        /// </summary>
        private static Vector4 RockTint(float grey, float blue)
        {
            var c = new Color(grey, grey * 0.98f, grey * blue).linear;
            return new Vector4(c.r, c.g, c.b, 1f);
        }

        /// <summary>A leaf colour given in sRGB (like TreeFactory's vertex colours, which foliage.gdshader turns linear):
        /// passed on raw, the crowns came out about three times too light, pale mint instead of green.</summary>
        private static Vector4 LeafTint(Color c, float t)
        {
            var l = new Color(Mathf.Max(c.r + t, 0f), Mathf.Max(c.g + t, 0f), Mathf.Max(c.b + t, 0f)).linear;
            return new Vector4(l.r, l.g, l.b, 1f);
        }

        private static Color CrownColor(string kind) => kind switch
        {
            "spruce" => new Color(0.17f, 0.3f, 0.2f),
            "oak" => new Color(0.22f, 0.35f, 0.12f),
            "birch" => new Color(0.36f, 0.5f, 0.2f),
            "pine" => new Color(0.2f, 0.33f, 0.19f),
            "willow" => new Color(0.33f, 0.44f, 0.2f),
            _ => new Color(0.19f, 0.34f, 0.13f),
        };

        private static float TrunkRadius(string kind) => kind switch
        {
            "spruce" => 0.145f, "oak" => 0.2f, "birch" => 0.084f, "pine" => 0.145f, "willow" => 0.24f, _ => 0.15f,
        };

        private static float R(Random rng, float a, float b) => a + (float)rng.NextDouble() * (b - a);

        /// <summary>Ground kept free by the landmarks (x, z, radius), and trees they ask for (Building.TreeSpots).</summary>
        public static List<(float X, float Z, float R)> Reserved { get; } = new();
        public static List<Vector3> LandmarkTrees { get; } = new();
        /// <summary>The wooded land round the map (Backdrop.Data.Stands, set by WorldView before Build).</summary>
        public static List<Vector4> FarStands { get; } = new();

        private static bool Clear(Lake lake, float x, float z, float pad = 3f, float path = 1.8f)
        {
            if (Lake.OnPier(x, z) || lake.Built(x, z, pad) || lake.PathDistance(x, z) <= path || lake.NearItem(x, z, pad + 1f))
                return false;   // lamps and signposts have no pad: trees grew round them in the woods (the moved villages)
            foreach (var (rx, rz, r) in Reserved)
                if ((x - rx) * (x - rx) + (z - rz) * (z - rz) < r * r)
                    return false;
            return true;
        }

        /// <summary>Scenery.ScatterTrees, ScatterGroundCover (bushes, hazel) and ScatterRocks.</summary>
        private static (List<Item>, List<(Vector3, float)>) Place(Lake lake)
        {
            var loc = lake.Location;
            var rng = new Random(lake.Seed * 7 + 11);
            var items = new List<Item>(20000);
            var solids = new List<(Vector3, float)>();
            var spots = new List<(float X, float Z, string Kind)>();
            var allTrees = new List<(float X, float Z)>();
            // A stable minimum spacing for the densely seeded lakeside belt. Keep the
            // original habitat samples so this does not change RNG for snags and weeds.
            const float gap = 3.35f;
            var occupied = new Dictionary<(int,int),List<(float x,float z)>>();
            bool HasRoom(float x,float z,bool landmark)
            {
                int ix=(int)MathF.Floor(x/gap), iz=(int)MathF.Floor(z/gap);
                if(!landmark)
                    for(int dx=-1;dx<=1;dx++)
                        for(int dz=-1;dz<=1;dz++)
                            if(occupied.TryGetValue((ix+dx,iz+dz),out var neighbours))
                                foreach(var p in neighbours)
                                    if((p.x-x)*(p.x-x)+(p.z-z)*(p.z-z)<gap*gap) return false;
                if(!occupied.TryGetValue((ix,iz),out var bucket)) occupied[(ix,iz)]=bucket=new();
                bucket.Add((x,z));
                return true;
            }

            void Plant(int k, float x, float z, float h, float s, float yaw, float tint, bool understorey, bool landmark=false)
            {
                string kind = Kinds[k];
                if(understorey) spots.Add((x,z,kind));
                allTrees.Add((x,z));
                if(lake.InsideMetres(x,z)>=-48f && !HasRoom(x,z,landmark)) return;
                var meshes = Plants.Get(kind);
                var rot = Quaternion.Euler(0f, yaw * Mathf.Rad2Deg, 0f);
                var pos = new Vector3(x, h - 0.1f, z);
                var scale = Vector3.one * s;
                if (meshes.Trunk != null)
                {
                    var bark = Col.Lin(meshes.TrunkColor + new Color(tint, tint, tint) * 0.5f);
                    items.Add(new Item(k, Matrix4x4.TRS(pos + Vector3.up * meshes.TrunkLift * s, rot, scale), Tint(bark, 0f)));
                }
                items.Add(new Item(5 + k, Matrix4x4.TRS(pos + Vector3.up * meshes.CrownLift * s, rot, scale), LeafTint(CrownColor(kind), tint)));
                if (lake.PlayDistance(x, z) < 2f)
                    solids.Add((new Vector3(x, h, z), TrunkRadius(kind) * s * 1.1f));
            }

            int Choose(float[] w, float pick)
            {
                float total = 0f;
                foreach (var v in w) total += v;
                float roll = pick * total;
                for (int k = 0; k < w.Length; k++)
                {
                    roll -= w[k];
                    if (roll <= 0f)
                        return k;
                }
                return 0;
            }

            // the woods inside the map
            float threshold = -0.2f + (1f - loc.TreeDensity) * 0.5f;
            int cap = (int)(2700 * Math.Min(loc.TreeDensity, 1.2f)), placed = 0;
            var weights = new float[Kinds.Length];
            for (int i = 0; i < 40000 && placed < cap; i++)
            {
                float x = R(rng, lake.XMin, lake.XMax), z = R(rng, lake.ZMin, lake.ZMax);
                float s = R(rng, 0.7f, 1.7f), tint = R(rng, -0.05f, 0.05f), pick = (float)rng.NextDouble(), yaw = (float)rng.NextDouble() * Mathf.PI * 2f;
                if (lake.ForestDensity(x, z) < threshold || lake.PlayDistance(x, z) > -34f)
                    continue;
                float h = lake.HeightAt(x, z);
                if (h < 1.2f || !Clear(lake, x, z))
                    continue;
                if (lake.HasAuthoredHabitats &&
                    (MathF.Abs(lake.HeightAt(x + 1f, z) - h) + MathF.Abs(lake.HeightAt(x, z + 1f) - h) > 1.2f))
                    continue;
                float inside = lake.InsideMetres(x, z);
                float sum = 0f;
                for (int k = 0; k < Kinds.Length; k++)
                {
                    float w = loc.TreeShare(Kinds[k]);
                    w *= Kinds[k] switch
                    {
                        "willow" => inside > -16f && inside < -1.5f ? 3f : 0f,
                        "pine" => h > 3f ? 1.6f : 0.5f,
                        "oak" => h < 8f ? 1f : 0.3f,
                        "spruce" => h > 5f ? 1.4f : 1f,
                        _ => 1f,
                    };
                    weights[k] = w;
                    sum += w;
                }
                if (sum <= 0f)
                    continue;
                Plant(Choose(weights, pick), x, z, h, s, yaw, tint, true);
                placed++;
            }

            // trees the landmarks ask for (the dike's row): tall birches and oaks
            foreach (var foot in LandmarkTrees)
            {
                float pick = (float)rng.NextDouble();
                Plant(pick < 0.65f ? 2 : 1, foot.x, foot.z, foot.y + 0.1f, R(rng, 1.15f, 1.45f), (float)rng.NextDouble() * Mathf.PI * 2f, R(rng, -0.1f, 0.1f), false, landmark:true);
            }

            // A band of trees closes the view around the lake and village.
            var rimWeights = new float[Kinds.Length];
            for (int k = 0; k < Kinds.Length; k++)
                rimWeights[k] = Kinds[k] switch
                {
                    "spruce" => loc.TreeShare("spruce") + 0.35f,
                    "pine" => loc.TreeShare("pine") + 0.2f,
                    "birch" => loc.TreeShare("birch") + 0.1f,
                    "oak" => loc.TreeShare("oak") * 0.6f + 0.04f,
                    _ => 0f,
                };
            const float cell = 2.8f;
            for (float gz = lake.ZMin - Lake.ForestMargin; gz < lake.ZMax + Lake.ForestMargin - cell; gz += cell)
                for (float gx = lake.XMin - Lake.ForestMargin; gx < lake.XMax + Lake.ForestMargin - cell; gx += cell)
                {
                    float x = gx + (float)rng.NextDouble() * cell, z = gz + (float)rng.NextDouble() * cell;
                    float s = R(rng, 0.9f, 2f), yaw = (float)rng.NextDouble() * Mathf.PI * 2f, tint = R(rng, -0.06f, 0.05f), pick = (float)rng.NextDouble();
                    float keep = (float)rng.NextDouble();
                    float d = lake.PlayDistance(x, z);
                    float shore = -lake.InsideMetres(x, z);
                    if (shore < 11f || (shore < 22f && keep > .5f) || (d < -22f && keep > .72f))
                        continue;
                    float h = lake.HeightAt(x, z);
                    if (h < 0.9f || !Clear(lake, x, z))
                        continue;
                    float slope = MathF.Abs(lake.HeightAt(x + 1.5f, z) - h) + MathF.Abs(lake.HeightAt(x, z + 1.5f) - h);
                    if (slope > 1.4f)
                        continue;
                    Plant(Choose(rimWeights, pick), x, z, h, s, yaw, tint, d < 0f && keep < 0.25f);
                }

            // bushes over the map, thick at its forest edge
            int maxBushes = (int)(900 * loc.BushDensity), bushes = 0;
            float highest = MathF.Min(loc.SnowLine - 2f, MathF.Max(40f, loc.RockLine));   // the 1:1 maps: up to the real tree line
            for (int i = 0; i < 30000 && bushes < maxBushes; i++)
            {
                float x = R(rng, lake.XMin, lake.XMax), z = R(rng, lake.ZMin, lake.ZMax);
                float roll = (float)rng.NextDouble(), s = R(rng, 0.7f, 1.4f), yaw = (float)rng.NextDouble() * 360f;
                float edge = lake.PlayDistance(x, z);
                if (edge > 3f)
                    continue;
                if (edge > -30f)
                    roll *= 0.4f;
                if (roll >= 0.12f)
                    continue;
                float h = lake.HeightAt(x, z);
                if (h < 1.0f || h > highest || !Clear(lake, x, z, 1.5f, 1.6f))
                    continue;
                items.Add(new Item(10, Matrix4x4.TRS(new Vector3(x, h, z), Quaternion.Euler(0, yaw, 0), Vector3.one * s), LeafTint(CrownColor("bush"), R(rng, -0.05f, 0.05f))));
                bushes++;
            }
            // hazel in the shade of the trees
            foreach (var (tx, tz, kind) in spots)
            {
                if (kind == "willow" || rng.NextDouble() >= 0.35f * loc.BushDensity)
                    continue;
                float a = (float)rng.NextDouble() * Mathf.PI * 2f, dd = R(rng, 2.2f, 4.5f);
                float x = tx + MathF.Cos(a) * dd, z = tz + MathF.Sin(a) * dd;
                float h = lake.HeightAt(x, z);
                if (h <= 1.1f || !Clear(lake, x, z, 1.5f, 1.6f))
                    continue;
                float sc = R(rng, 0.8f, 1.5f);
                items.Add(new Item(11, Matrix4x4.TRS(new Vector3(x, h + 0.7f * sc - 0.15f, z), Quaternion.Euler(0, (float)rng.NextDouble() * 360f, 0),
                    new Vector3(sc, sc * R(rng, 0.9f, 1.3f), sc)), LeafTint(new Color(0.26f, 0.42f, 0.13f), R(rng, -0.05f, 0.05f))));
            }

            // ---- the small plants (Scenery.ScatterGroundCover's flowers and tufts, ferns round the trees, ScatterReeds,
            // ScatterShoreline, ScatterWaterPlants); colours are the Godot ones, made linear for FS/Plant
            Vector4 Lin(Color c) { var l = Col.Lin(c); return new Vector4(l.r, l.g, l.b, 1f); }
            Vector4 Tn(Color c, float t) => Lin(new Color(c.r + t, c.g + t, c.b + t));
            // the reed model is coloured and sized itself: a uniform scale and a white tint; the built reed is stretched and tinted
            bool reedModel = _reedModelled;
            Vector3 ReedSize(float built, float model) => reedModel ? Vector3.one * model : new Vector3(1f, built, 1f);
            Vector4 ReedTint(Color built, float t) => Tn(reedModel ? Color.white : built, t);
            Matrix4x4 Yaw(Vector3 at, Vector3 scale) => Matrix4x4.TRS(at, Quaternion.Euler(0f, (float)rng.NextDouble() * 360f, 0f), scale);
            Color[] palette = { new(0.97f, 0.97f, 0.92f), new(0.98f, 0.85f, 0.2f), new(0.92f, 0.4f, 0.6f), new(0.6f, 0.4f, 0.85f), new(0.9f, 0.25f, 0.2f) };
            int maxFlowers = (int)(3400 * loc.FlowerDensity), maxTufts = (int)(7000 * Math.Max(loc.BushDensity, 0.7f)), flowers = 0, tufts = 0;
            for (int i = 0; i < 90000 && (flowers < maxFlowers || tufts < maxTufts); i++)
            {
                float x = R(rng, lake.XMin, lake.XMax), z = R(rng, lake.ZMin, lake.ZMax);
                float roll = (float)rng.NextDouble(), s = R(rng, 0.7f, 1.4f);
                float edge = lake.PlayDistance(x, z);
                if (edge > 3f)
                    continue;
                if (edge > -30f)
                    roll *= 0.4f;
                if (roll < 0.12f)
                    continue;   // the bushes' share (placed above)
                float h = lake.HeightAt(x, z);
                if (h < 1.0f || h > highest || !Clear(lake, x, z, 1.5f, 1.6f))
                    continue;
                float patch = lake.NoiseAt(x * 3f + 40f, z * 3f - 70f);
                if (roll < 0.4f && patch > 0f && flowers < maxFlowers)
                {
                    items.Add(new Item(Flower, Yaw(new Vector3(x, h - 0.03f, z), new Vector3(s, s * R(rng, 0.7f, 1.3f), s)), Lin(palette[rng.Next(palette.Length)])));
                    flowers++;
                }
                else if (tufts < maxTufts && patch > -0.35f)
                {
                    var g = new Color(loc.GrassColor.R, loc.GrassColor.G, loc.GrassColor.B);
                    items.Add(new Item(Tuft, Yaw(new Vector3(x, h - 0.05f, z), new Vector3(s, s * 1.2f, s)), Tn(Color.Lerp(g, new Color(0.5f, 0.65f, 0.25f), 0.35f), R(rng, -0.06f, 0.06f))));
                    tufts++;
                }
            }
            foreach (var (tx, tz, kind) in spots)
            {
                if (kind == "willow")
                    continue;
                int nf = kind == "pine" ? 1 : rng.Next(1, 5);
                for (int f = 0; f < nf; f++)
                {
                    float a = (float)rng.NextDouble() * Mathf.PI * 2f, dd = R(rng, 0.8f, 3.5f);
                    float x = tx + MathF.Cos(a) * dd, z = tz + MathF.Sin(a) * dd;
                    float h = lake.HeightAt(x, z);
                    if (h < 1.1f || !Clear(lake, x, z, 1.5f, 1.6f))
                        continue;
                    float sc = R(rng, 0.7f, 1.3f);
                    items.Add(new Item(Fern, Yaw(new Vector3(x, h - 0.03f, z), Vector3.one * sc), Tn(new Color(0.28f, 0.48f, 0.15f), R(rng, -0.06f, 0.04f))));
                }
            }

            // shorelines: the lake, its bays, its islands
            var shores = new List<(float X, float Z, float Rx, float Rz, bool Island)> { (0f, loc.OutlineCz, loc.OutlineRx, loc.OutlineRz, false) };
            foreach (var entry in loc.Lobes)
                if (Data.LocationData.Numbers(entry) is { Length: >= 4 } l)
                    shores.Add((l[0], l[1], l[2], l[3], false));
            foreach (var entry in loc.Islands)
                if (Data.LocationData.Numbers(entry) is { Length: >= 3 } il)
                    shores.Add((il[0], il[1], il[2], il[2], true));
            (float X, float Z, float Rx, float Rz, bool Island) Shore(System.Random rng, float main) =>
                shores.Count == 1 || rng.NextDouble() < main ? shores[0] : shores[rng.Next(1, shores.Count)];
            (float X, float Z) ShorePlant(System.Random rng, float main, float islandMin, float islandMax, float basinMin, float basinMax)
            {
                if (lake.TryShorePoint(rng, out float x, out float z))
                    return (x, z);
                var sh = Shore(rng, main);
                float angle = (float)rng.NextDouble() * Mathf.PI * 2f;
                float shrink = sh.Island ? R(rng, islandMin, islandMax) : R(rng, basinMin, basinMax);
                return (sh.X + sh.Rx * shrink * MathF.Cos(angle), sh.Z + sh.Rz * shrink * MathF.Sin(angle));
            }
            bool InWetland(float x, float z, float min)
            {
                float wetland = lake.WetlandAt(x, z);
                return wetland < 0f || wetland > min;
            }
            static bool NearPier(float x, float z) => MathF.Abs(x) < 12f && z > -18f;

            // Hand-placed shore accents use the same reeds and depth checks as the scattered shore plants.
            foreach (var entry in loc.ReedBanks)
            {
                if (Data.LocationData.Numbers(entry) is not { Length: >= 3 } bank || bank[2] <= 0f)
                    continue;
                var authored = new System.Random(lake.Seed ^ 5921);
                for (int i = 0; i < 230; i++)
                {
                    float x = bank[0] + R(authored, -bank[2], bank[2]);
                    float z = bank[1] + R(authored, -2.5f, 2.5f);
                    float height = lake.HeightAt(x, z);
                    if (height < -.65f || height > .22f || MathF.Abs(x) < 2.2f)
                        continue;
                    float scale = R(authored, 0.9f, 1.35f);
                    var turn = Quaternion.Euler(R(authored, -6f, 6f), R(authored, 0f, 360f), R(authored, -6f, 6f));
                    items.Add(new Item(Reed, Matrix4x4.TRS(new Vector3(x, height, z), turn, ReedSize(scale, scale * 0.8f)),
                        ReedTint(new Color(.44f, .49f, .24f), R(authored, -.06f, .06f))));
                }
            }

            void Reeds(System.Random rng, int maxReeds, int maxTries)
            {
                int reeds = 0;
                for (int tries = 0; reeds < maxReeds && tries < maxTries; tries++)
                {
                    var (x, z) = ShorePlant(rng, 0.5f, 1f, 1.6f, 0.85f, 1.04f);
                    if ((MathF.Abs(x) < 9f && z > -14f) || !InWetland(x, z, 0.55f) || lake.TryBridgeDeck(x, z, out _))
                        continue;
                    float d = lake.DepthAt(x, z);
                    if (d < 0.15f || d > 0.9f || (!lake.HasAuthoredHabitats && lake.ForestDensity(x * 1.7f, z * 1.7f) < 0f))
                        continue;
                    for (int k = 0; k < 5; k++)
                    {
                        float rx = x + R(rng, -0.8f, 0.8f), rz = z + R(rng, -0.8f, 0.8f);
                        float hh = R(rng, 0.9f, 1.5f) / 1.42f;
                        var rot = Quaternion.Euler(R(rng, -7f, 7f), (float)rng.NextDouble() * 360f, R(rng, -7f, 7f));
                        var origin = new Vector3(rx, lake.HeightAt(rx, rz), rz);
                        // a reed clump, or (one in three) a whole cattail plant beside it (Plants.SmallPlant "cattail")
                        float tint = R(rng, -0.05f, 0.05f);
                        if (rng.NextDouble() < 0.35f)
                            items.Add(new Item(Cattail, Matrix4x4.TRS(origin, rot, new Vector3(1f, hh, 1f)), Tn(Color.white, tint)));
                        else
                            items.Add(new Item(Reed, Matrix4x4.TRS(origin, rot, ReedSize(hh, 0.72f + 0.35f * (hh - 0.634f) / 0.42f)),
                                ReedTint(new Color(0.42f, 0.5f, 0.2f), tint)));
                        reeds++;
                    }
                }
            }
            void RushesAndIrises(System.Random rng, int maxRushes, int maxIrises, int maxTries)
            {
                int rushes = 0, irises = 0;
                for (int tries = 0; (rushes < maxRushes || irises < maxIrises) && tries < maxTries; tries++)
                {
                    var (x, z) = ShorePlant(rng, 0.6f, 0.95f, 1.25f, 0.93f, 1.08f);
                    if (NearPier(x, z) || !InWetland(x, z, 0.32f) || lake.TryBridgeDeck(x, z, out _))
                        continue;
                    float inside = lake.InsideMetres(x, z), depth = lake.DepthAt(x, z);
                    if (inside > 0f && depth > 0f && depth < 0.35f && rushes < maxRushes)
                    {
                        float sc = R(rng, 0.7f, 1.3f);
                        items.Add(new Item(Rush, Yaw(new Vector3(x, -depth, z), new Vector3(sc, sc * R(rng, 0.9f, 1.4f), sc)), Tn(new Color(0.22f, 0.34f, 0.13f), R(rng, -0.04f, 0.04f))));
                        rushes++;
                    }
                    else if (inside > -2.5f && inside < 0.4f && irises < maxIrises && lake.NoiseAt(x * 2f - 30f, z * 2f + 11f) > 0.1f && Clear(lake, x, z, 1.5f, 1.6f))
                    {
                        float h = MathF.Max(lake.HeightAt(x, z), -depth), sc = R(rng, 0.8f, 1.2f);
                        items.Add(new Item(Iris, Yaw(new Vector3(x, h - 0.02f, z), Vector3.one * sc), Tn(new Color(0.3f, 0.45f, 0.18f), R(rng, -0.04f, 0.04f))));
                        if (rng.NextDouble() < 0.7f)
                            items.Add(new Item(IrisFlower, Yaw(new Vector3(x + 0.05f, h - 0.02f, z), Vector3.one * sc), Lin(new Color(0.98f, 0.84f, 0.15f))));
                        irises++;
                    }
                }
            }
            Reeds(rng, (int)(4200 * Math.Min(loc.ReedDensity, 2f)), 90000);
            RushesAndIrises(rng, (int)(1400 * Math.Clamp(loc.ReedDensity, 0.3f, 2f)), (int)(320 * Math.Max(loc.ReedDensity, 0.2f)), 60000);
            // stage 4b: fuller shore beds on Medium plants and up (reeds +30 %, rushes +60 %, irises +50 %) from their own
            // random stream, so the lily and weed beds, the sunken wood and everything after keep their places
            if (Settings.Plants >= 2)
            {
                var more = new System.Random(lake.Seed ^ 0x4b5e);
                Reeds(more, (int)(1260 * Math.Min(loc.ReedDensity, 2f)), 40000);
                RushesAndIrises(more, (int)(840 * Math.Clamp(loc.ReedDensity, 0.3f, 2f)), (int)(160 * Math.Max(loc.ReedDensity, 0.2f)), 40000);
            }

            int patches = (int)MathF.Round(30 * loc.LilyDensity), weedPatches = (int)MathF.Round(22 * loc.LilyDensity), made = 0, madeWeeds = 0;
            for (int tries = 0; (made < patches || madeWeeds < weedPatches) && tries < 20000; tries++)
            {
                bool weed = made >= patches || (madeWeeds < weedPatches && rng.NextDouble() < 0.4f);
                var (cx, cz) = ShorePlant(rng, 0.45f, 1.1f, 1.8f, 0.72f, 0.97f);
                if (NearPier(cx, cz) || !InWetland(cx, cz, 0.35f))
                    continue;
                float depth = lake.DepthAt(cx, cz);
                if (weed ? depth < 0.9f || depth > 3.2f : depth < 0.4f || depth > 2.2f)
                    continue;
                if (weed) madeWeeds++; else made++;
                float radius = R(rng, 1.6f, weed ? 3.5f : 5f);
                WeedBeds.Add((cx, cz, radius));
                int count = (int)(radius * radius * R(rng, weed ? 0.9f : 2.2f, weed ? 1.6f : 3.6f));
                bool yellowPatch = !weed && rng.NextDouble() < 0.3f;
                for (int k = 0; k < count; k++)
                {
                    float a = (float)rng.NextDouble() * Mathf.PI * 2f, d = radius * MathF.Sqrt((float)rng.NextDouble());
                    float x = cx + MathF.Cos(a) * d, z = cz + MathF.Sin(a) * d;
                    float dd = lake.DepthAt(x, z);
                    if (dd < 0.25f || dd > 3.4f || NearPier(x, z))
                        continue;
                    if (weed)
                    {
                        float sc = R(rng, 0.8f, 1.3f);
                        items.Add(new Item(Pondweed, Yaw(new Vector3(x, 0.002f, z), new Vector3(sc, 1f, sc)), Tn(Color.white, R(rng, -0.12f, 0.02f))));
                        continue;
                    }
                    float r = R(rng, 0.15f, yellowPatch ? 0.26f : 0.34f);
                    items.Add(new Item(LilyPad, Yaw(new Vector3(x, 0.004f * (k % 4), z), new Vector3(r, 1f, r)), Tn(Color.white, R(rng, -0.2f, 0f))));
                    if (rng.NextDouble() < (yellowPatch ? 0.12f : 0.14f))
                    {
                        var at = new Vector3(x + R(rng, -0.05f, 0.05f), 0.018f, z + R(rng, -0.05f, 0.05f));
                        var sc = Vector3.one * R(rng, 0.85f, 1.25f);
                        if (yellowPatch)
                            items.Add(new Item(YellowLily, Yaw(at + Vector3.up * 0.03f, sc), Vector4.one));
                        else
                            items.Add(new Item(LilyFlower, Yaw(at, sc), rng.NextDouble() < 0.25f ? Lin(new Color(1f, 0.82f, 0.88f)) : Vector4.one));
                    }
                }
            }

            // sunken wood: grey weathered branches poking out of the water off wooded banks (Scenery.ScatterSunkenWood)
            int woods = 0;
            for (int tries = 0; woods < 16 && tries < 4000; tries++)
            {
                var (cx, cz) = ShorePlant(rng, 0.45f, 1.05f, 1.5f, 0.8f, 0.97f);
                float depth = lake.DepthAt(cx, cz);
                if (depth < 0.6f || depth > 3f || NearPier(cx, cz))
                    continue;
                bool crowded = false;
                foreach (var (wx, wz, _) in SunkenWood)
                    if ((wx - cx) * (wx - cx) + (wz - cz) * (wz - cz) < 196f)
                        crowded = true;
                if (crowded)
                    continue;
                float nearest = float.MaxValue;
                foreach (var (tx, tz) in allTrees)
                    nearest = MathF.Min(nearest, (tx - cx) * (tx - cx) + (tz - cz) * (tz - cz));
                if (nearest > 30f * 30f && rng.NextDouble() > 0.15f)
                    continue;
                SunkenWood.Add((cx, cz, R(rng, 1.5f, 2.8f)));
                woods++;
                int branches = rng.Next(1, 4);
                for (int b = 0; b < branches; b++)
                {
                    float lean = R(rng, 0.35f, 0.9f), yaw = (float)rng.NextDouble() * Mathf.PI * 2f;
                    float len = (depth + R(rng, 0.6f, 1.6f)) / MathF.Cos(lean);
                    var rot = Quaternion.Euler(0f, yaw * Mathf.Rad2Deg, 0f) * Quaternion.Euler(lean * Mathf.Rad2Deg, 0f, 0f);
                    var foot = new Vector3(cx + R(rng, -1f, 1f), -depth, cz + R(rng, -1f, 1f));
                    var up = rot * Vector3.up;
                    float g = R(rng, 0.32f, 0.46f);
                    var tint = Lin(new Color(g, g * 0.93f, g * 0.84f));
                    items.Add(new Item(Stem, Matrix4x4.TRS(foot + up * len * 0.5f, rot, new Vector3(1f, len, 1f)), tint));
                    float twig = len * R(rng, 0.3f, 0.45f);
                    var trot = Quaternion.Euler(0f, (yaw + R(rng, -1.2f, 1.2f)) * Mathf.Rad2Deg, 0f) * Quaternion.Euler((lean + R(rng, 0.5f, 0.9f)) * Mathf.Rad2Deg, 0f, 0f);
                    var fork = foot + up * len * R(rng, 0.65f, 0.85f);
                    items.Add(new Item(Stem, Matrix4x4.TRS(fork + trot * Vector3.up * twig * 0.5f, trot, new Vector3(0.55f, twig, 0.55f)), tint));
                }
            }

            // boulders by the shore and on the hills
            bool SeatBoulder(float x, float z, float height, Vector3 scale, float originalSink, out float centre)
            {
                centre = height - originalSink;
                if (!lake.HasBakedTerrain)
                    return true;

                // Keep scree on banks and ledges. The flattened underside of the mesh needs support
                // across its footprint, even when its centre happens to touch a cliff.
                float radius = MathF.Min(scale.x, scale.z) * 0.65f;
                float low = MathF.Min(MathF.Min(lake.HeightAt(x - radius, z), lake.HeightAt(x + radius, z)),
                    MathF.Min(lake.HeightAt(x, z - radius), lake.HeightAt(x, z + radius)));
                float drop = MathF.Max(0f, height - low);
                centre = height - MathF.Max(originalSink, 0.18f * scale.y + drop * 0.5f);
                return drop <= scale.y * 0.85f;
            }

            int maxRocks = (int)(160 * loc.RockDensity), rocks = 0;
            float size = loc.RockDensity > 1.5f ? 1.7f : 1f;
            for (int tries = 0; rocks < maxRocks && tries < 30000; tries++)
            {
                float x = R(rng, lake.XMin, lake.XMax), z = R(rng, lake.ZMin, lake.ZMax);
                if (lake.PlayDistance(x, z) > 0f || (MathF.Abs(x) < 6f && z > -6f && z < 12f))
                    continue;
                float inside = lake.InsideMetres(x, z), h = lake.HeightAt(x, z);
                bool nearShore = inside > -6f && inside < 4f;
                bool hills = h > 5f && rng.NextDouble() < 0.1f * loc.RockDensity;
                if (!(nearShore || hills) || !Clear(lake, x, z, 1f, 1f))
                    continue;
                if (lake.ForestDensity(x * 2f + 7f, z * 2f) < 0.1f && nearShore)
                    continue;
                var scale = new Vector3(R(rng, 0.3f, 1.1f), R(rng, 0.2f, 0.6f), R(rng, 0.3f, 1f)) * size;
                if (!SeatBoulder(x, z, h, scale, 0f, out float centre))
                    continue;
                float gr = R(rng, 0.38f, 0.55f);
                items.Add(new Item(12 + rocks % 3, Matrix4x4.TRS(new Vector3(x, centre, z), Quaternion.Euler(0, (float)rng.NextDouble() * 360f, 0), scale), RockTint(gr, 0.93f)));
                solids.Add((new Vector3(x, h, z), (scale.x + scale.z) * 0.5f * 0.85f));
                rocks++;
            }
            // Sample real water edges in small colonies. Reserve the landing, paths and gaps for casts.
            var margins = new Random(96373);
            int colonies = 0;
            for (int attempt = 0; attempt < 12500 && colonies < 720; attempt++)
            {
                float x, z;
                if (attempt < 680)
                {
                    x = R(margins, -32f, 32f);
                    z = R(margins, -32f, 32f);
                }
                else if (!lake.TryShorePoint(margins, out x, out z)) break;
                if (MathF.Abs(lake.InsideMetres(x,z)) > 3.2f || x*x+z*z<49f ||
                    lake.NoiseAt(x*4f,z*4f)<-.18f || !Clear(lake,x,z,.7f,1.8f)) continue;
                colonies++;
                float mix = R(margins,0f,1f);
                for (int n=0; n<9; n++)
                {
                    float px=x+R(margins,-1.7f,1.7f), pz=z+R(margins,-1.7f,1.7f);
                    if (px*px+pz*pz<42f || lake.TryBridgeDeck(px,pz,out _) || !Clear(lake,px,pz,.55f,1.6f)) continue;
                    float y=lake.HeightAt(px,pz);
                    if (y<-.55f || y>.95f) continue;
                    var pt=new Vector3(px,y,pz);
                    var rot=Quaternion.Euler(0,R(margins,0f,360f),0);
                    float bankSize=R(margins,.62f,1.19f);
                    int id;
                    if (y<-.11f && mix<.53f && loc.ReedDensity>0f)
                    {
                        if (n>3) continue;
                        id=Reed;
                        bankSize*=.64f;
                    }
                    else if (y<-.18f) continue;
                    else if (y<.16f && mix>.72f && (InWetland(px,pz,.18f) ||
                        (px*px+pz*pz<900f && n%2==0))) id=BankGroup+1;
                    else if (y<.29f && mix<.81f) id=BankGroup;
                    else if (y>.4f && mix<.23f && n==0)
                    {
                        items.Add(new Item(10,Matrix4x4.TRS(pt,rot,Vector3.one*(bankSize*.58f)),LeafTint(CrownColor("bush"),-.02f)));
                        continue;
                    }
                    else if (y>.045f && n%2==0)
                    {
                        var normal=new Vector3(lake.HeightAt(px-.1f,pz)-lake.HeightAt(px+.1f,pz),.2f,
                            lake.HeightAt(px,pz-.1f)-lake.HeightAt(px,pz+.1f)).normalized;
                        if (normal.y<.8f) continue;
                        rot=Quaternion.FromToRotation(Vector3.up,normal)*rot;
                        pt.y+=.004f;
                        id=BankGroup+2;
                    }
                    else
                    {
                        float a=bankSize*R(margins,.04f,.16f);
                        var sc=new Vector3(a,a*.53f,a*.82f);
                        if (SeatBoulder(px,pz,y,sc,a*.11f,out float cy))
                            items.Add(new Item(12+n%3,Matrix4x4.TRS(new Vector3(px,cy,pz),rot,sc),RockTint(R(margins,.28f,.47f),.95f)));
                        continue;
                    }
                    if (id!=BankGroup+2) pt.y-=.036f;
                    items.Add(new Item(id,Matrix4x4.TRS(pt,rot,Vector3.one*bankSize),Tn(Color.white,R(margins,-.15f,.02f))));
                }
            }
            // Short wet-bank fans at the flanks of the landing, never in the casting corridor.
            for (int side=-1; side<=1; side+=2)
            {
                var square=loc.PlazaCenter;
                float norm=MathF.Max(1f, MathF.Sqrt(square.X*square.X+square.Y*square.Y));
                for (int patch=0; patch<4; patch++)
                {
                    float along=side*(5.2f+patch*4.6f);
                    for (float land=-9f; land<10f; land+=.38f)
                    {
                        float x=(along*square.Y+land*square.X)/norm;
                        float z=(land*square.Y-along*square.X)/norm;
                        float y=lake.HeightAt(x,z);
                        if (y<-.045f || y>.14f || !Clear(lake,x,z,.7f,1.9f)) continue;
                        for (int blade=0; blade<6; blade++)
                        {
                            float px=x+R(margins,-.73f,.73f),pz=z+R(margins,-.73f,.73f);
                            float h=lake.HeightAt(px,pz);
                            if (h<-.14f || h>.26f || !Clear(lake,px,pz,.45f,1.55f)) continue;
                            int group=blade<2 && patch%2==0 ? BankGroup+1 : BankGroup;
                            items.Add(new Item(group,Matrix4x4.TRS(new Vector3(px,h-.04f,pz),
                                Quaternion.Euler(0,R(margins,0,360),0),Vector3.one*R(margins,.65f,1.1f)),Vector4.one));
                        }
                        break;
                    }
                }
            }
            // Low outcrops and scattered cobbles follow actual shoreline
            // samples. Their own seed leaves the existing forest unchanged.
            var shingle = new System.Random(28173);
            int banks = 0;
            for (int attempt = 0; attempt < 1600 && banks < 210; attempt++)
            {
                var (sx, sz) = ShorePlant(shingle, .6f, .97f, 1.06f, .96f, 1.02f);
                if (lake.NoiseAt(sx * 8f, sz * 8f) < -.25f || !Clear(lake, sx, sz)) continue;
                float angle = R(shingle, 0f, 6.283185f);
                int stones = shingle.Next(3, 9);
                bool hasStones = false;
                for (int n = 0; n < stones; n++)
                {
                    float d = n == 0 ? 0f : R(shingle, -1.65f, 1.65f);
                    float px = sx + MathF.Cos(angle) * d + R(shingle, -.36f, .36f);
                    float pz = sz + MathF.Sin(angle) * d + R(shingle, -.36f, .36f);
                    float y = lake.HeightAt(px, pz);
                    if (y < -.12f || y > .93f || !Clear(lake, px, pz, 1f, 1.35f)) continue;
                    float a = n == 0 ? R(shingle, .28f, .52f) : R(shingle, .08f, .26f);
                    var sc = new Vector3(a, a * R(shingle, .34f, .55f), a * R(shingle, .62f, .94f));
                    if (!SeatBoulder(px, pz, y, sc, sc.y * .24f, out float cy)) continue;
                    var turn = Quaternion.Euler(R(shingle, -9f, 9f), R(shingle, 0f, 360f), R(shingle, -8f, 8f));
                    items.Add(new Item(12 + n % 3, Matrix4x4.TRS(new Vector3(px, cy, pz), turn, sc),
                        RockTint(R(shingle, .31f, .48f) + .05f * y, .93f)));
                    hasStones = true;
                }
                if (hasStones) banks++;
            }
            // the photographed rocks: groups on the slopes (a bigger stone and smaller ones slid down from it), some in
            // the woods' flat ground, tilted with the slope and set into it
            int clusters = 0, wantClusters = (int)(110 + 80 * loc.RockDensity);
            float H(float x, float z) => lake.HeightAt(x, z);
            for (int tries = 0; clusters < wantClusters && tries < 60000; tries++)
            {
                float x = R(rng, lake.XMin - Lake.ForestMargin * 0.7f, lake.XMax + Lake.ForestMargin * 0.7f);
                float z = R(rng, lake.ZMin - Lake.ForestMargin * 0.7f, lake.ZMax + Lake.ForestMargin * 0.7f);
                float d = lake.PlayDistance(x, z);
                if (d > 80f)
                    continue;
                float h = H(x, z);
                if (h < 0.7f || h > loc.SnowLine - 1f)
                    continue;
                float gx = (H(x + 1f, z) - H(x - 1f, z)) * 0.5f, gz = (H(x, z + 1f) - H(x, z - 1f)) * 0.5f;
                float slope = MathF.Sqrt(gx * gx + gz * gz);
                if (slope < 0.25f && rng.NextDouble() > 0.12)
                    continue;
                if (!Clear(lake, x, z, 2.5f, 2.2f))
                    continue;
                var down = slope > 1e-3f ? new Vector2(-gx, -gz) / slope : new Vector2(1f, 0f);
                int n = 1 + rng.Next(5);
                for (int j = 0; j < n; j++)
                {
                    float big = j == 0 ? (rng.NextDouble() < 0.12 ? R(rng, 2.6f, 4.2f) : R(rng, 1.2f, 2.4f)) : R(rng, 0.35f, 1.3f);
                    float along = j == 0 ? 0f : R(rng, 0.6f, 4.5f), across = j == 0 ? 0f : R(rng, -1.8f, 1.8f);
                    float px = x + down.x * along - down.y * across, pz = z + down.y * along + down.x * across;
                    if (j > 0 && !Clear(lake, px, pz, 1.5f, 1.8f))
                        continue;
                    float ph = H(px, pz);
                    if (ph < 0.4f)
                        continue;
                    float hx = (H(px + 0.7f, pz) - H(px - 0.7f, pz)) / 1.4f, hz = (H(px, pz + 0.7f) - H(px, pz - 0.7f)) / 1.4f;
                    var normal = new Vector3(-hx, 1f, -hz).normalized;
                    var lean = Quaternion.FromToRotation(Vector3.up, Vector3.Slerp(Vector3.up, normal, 0.75f));
                    var rot = lean * Quaternion.Euler(R(rng, -8f, 8f), (float)rng.NextDouble() * 360f, R(rng, -8f, 8f));
                    var sc = new Vector3(big, big * R(rng, 0.75f, 1.3f), big * R(rng, 0.85f, 1.15f));
                    float sink = big * 0.12f + MathF.Sqrt(hx * hx + hz * hz) * big * 0.4f;
                    var at = new Vector3(px, ph - sink, pz);
                    float bright = R(rng, 0.78f, 1.08f), warm = R(rng, -0.04f, 0.04f);
                    int model = rng.Next(RockNames.Length);
                    items.Add(new Item(RockGroup + model, Matrix4x4.TRS(at, rot, sc), new Vector4(bright + warm, bright, bright - warm, R(rng, 0f, 0.8f))));
                    if (lake.PlayDistance(px, pz) < 2f && big > 0.6f)
                        solids.Add((new Vector3(px, ph, pz), big * 0.45f));
                }
                clusters++;
            }
            int mountain = 0;
            for (int tries = 0; mountain < 60 + 50 * loc.RockDensity && tries < 20000; tries++)
            {
                float x = R(rng, lake.XMin, lake.XMax), z = R(rng, lake.ZMin, lake.ZMax);
                float d = lake.PlayDistance(x, z);
                if (d < -6f || d > 100f)
                    continue;
                float h = lake.HeightAt(x, z);
                if (h < 3f || h > loc.SnowLine - 3f || lake.NoiseAt(x * 2.5f + 11f, z * 2.5f) < 0.05f)
                    continue;
                float sz = R(rng, 1.2f, 3.6f) * (0.8f + 0.4f * loc.RockDensity);
                var scale = new Vector3(R(rng, 0.8f, 1.3f), R(rng, 0.45f, 0.8f), R(rng, 0.8f, 1.2f)) * sz;
                if (!SeatBoulder(x, z, h, scale, sz * 0.15f, out float centre))
                    continue;
                float gr = R(rng, 0.4f, 0.56f);
                items.Add(new Item(12 + (rocks + mountain) % 3, Matrix4x4.TRS(new Vector3(x, centre, z), Quaternion.Euler(0, (float)rng.NextDouble() * 360f, 0), scale), RockTint(gr, 0.94f)));
                mountain++;
            }
            return (items, solids);
        }

        // ---------------------------------------------------------------- materials
        private static Shader FindShader(string name) => Shader.Find(name) ?? Shader.Find("Standard");

        private Material LeafMaterial() => _foliage ??= HdLook.Ready(new Material(FindShader("FS/Foliage")) { name = "Leaves", enableInstancing = true, mainTexture = LeafPainter.Leaves });
        private Material NeedleMaterial() => _needles ??= HdLook.Ready(new Material(FindShader("FS/Foliage")) { name = "Needles", enableInstancing = true, mainTexture = LeafPainter.Needles });

        private readonly Material?[] _plant = new Material?[2];

        private Material PlantMaterial(bool floating)
        {
            int i = floating ? 1 : 0;
            if (_plant[i] != null)
                return _plant[i]!;
            var m = HdLook.Ready(new Material(FindShader("FS/Plant")) { name = floating ? "Floating" : "Plant", enableInstancing = true });
            m.SetFloat("_Float", floating ? 1f : 0f);
            m.SetFloat("_Gloss", floating ? 0.45f : 0.2f);
            return _plant[i] = m;
        }

        private Material? _reedMat;

        /// <summary>The reed model's material: FS/Plant (vertex colour, two-sided, the foliage wind) swaying further.</summary>
        private Material ReedMaterial()
        {
            if (_reedMat != null)
                return _reedMat;
            _reedMat = new Material(PlantMaterial(false)) { name = "Reed" };
            _reedMat.SetFloat("_Sway", ReedSway);
            _reedMat.SetFloat("_Gloss", 0.3f);
            return _reedMat;
        }

        private Material RockMaterial()
        {
            if (_rock != null)
                return _rock;
            _rock = HdLook.Ready(new Material(FindShader("FS/Rock")) { name = "Rock", enableInstancing = true });
            _rock.SetTexture("_Noise", ProcTextures.NoiseField);
            if (GroundLayers.Albedo != null)
            {
                _rock.SetTexture("_GroundAlb", GroundLayers.Albedo);
                _rock.SetTexture("_GroundNrm", GroundLayers.Normal);
                _rock.SetVector("_RockMean", GroundLayers.Means[5]);   // already linear (SetColor would linearise it again)
            }
            return _rock;
        }

        private static void SetPlantBark(Material material, string kind, Texture2D diffuse)
        {
            material.mainTexture = diffuse;
            if (kind == "willow") { material.EnableKeyword("BARK_TRIPLANAR"); material.SetFloat("_BarkTriplanar", 1f); }
            if (BarkPicture(kind, true) is { } normal)
            {
                material.EnableKeyword("BARK_SCAN");
                material.SetFloat("_BarkScan", 1f);
                material.SetTexture("_BarkNormal", normal);
                material.SetFloat("_NormalStrength", kind == "birch" || kind == "rowan" ? 1.05f : 1.45f);
            }
            material.SetFloat("_WoodExposure", kind == "birch" ? 0.52f : 0.55f);
        }

        private static Texture2D? BarkPicture(string kind, bool normal = false) => kind switch
        {
            "pine" => Photos.Picture("pine_bark", normal ? "nor" : "diff", normal),
            "oak" or "birch" or "spruce" or "willow" or "maple" or "rowan" =>
                Photos.Picture("tree_bark", normal ? kind + "_n" : kind, normal),
            _ => null
        };

        private Material BarkMaterial(string kind)
        {
            var key = (kind, Photos.Limit);
            if (_bark.TryGetValue(key, out var m))
                return m;
            string id = kind is "pine" or "spruce" ? "pine_bark" : "bark_brown_02";
            m = HdLook.Ready(new Material(FindShader("FS/Bark")) { name = "Bark_" + kind, enableInstancing = true });
            var diff = BarkPicture(kind) ?? (kind == "birch" ? BirchBark() : Load(id, "diff"));
            var nor = BarkPicture(kind, true) ?? (kind == "birch" ? null : Photos.Picture(id, "nor", true));
            if (diff != null)
            {
                m.SetTexture("_MainTex", diff);
                m.SetVector("_Mean", Mean(diff));   // already linear: SetColor would linearise it again (orange, clipped trunks)
            }
            if (nor != null)
                m.SetTexture("_BumpMap", nor);
            else
                m.SetFloat("_Relief", 0f);
            m.SetFloat("_Rough", 0.88f);
            return _bark[key] = m;
        }

        private static readonly Dictionary<string, Texture2D?> Loaded = new();

        private static Texture2D? Load(string id, string name, float coverage = 0f)
        {
            string key = id + "/" + name;
            if (Loaded.TryGetValue(key, out var t))
                return t;
            // the Textures setting's size (Low 1K, Medium 2K, High+ 4K), compressed once and kept in TexCache; cut-out
            // pictures (coverage = their cutoff) with mips that keep what passes the alpha test
            string? file = TexCache.Find(Path.Combine(GroundLayers.Dir(id), name));
            t = file != null ? TexCache.Picture(file, GroundLayers.SizeForQuality, false, true, key, TextureWrapMode.Repeat, 8, coverage) : null;
            return Loaded[key] = t;
        }

        /// <summary>The average colour of a picture (linear), from a small copy.</summary>
        private static Color Mean(Texture2D t)
        {
            var rt = RenderTexture.GetTemporary(16, 16, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            Graphics.Blit(t, rt);
            var prev = RenderTexture.active;
            RenderTexture.active = rt;
            var small = new Texture2D(16, 16, TextureFormat.RGBA32, false);
            small.ReadPixels(new Rect(0, 0, 16, 16), 0, 0);
            RenderTexture.active = prev;
            RenderTexture.ReleaseTemporary(rt);
            var sum = Color.black;
            foreach (var p in small.GetPixels())
                sum += p.linear;
            Destroy(small);
            return sum / 256f;
        }

        private static Texture2D? _birch;

        /// <summary>Painted birch bark (GroundTextures.Bark birch): chalk white with dark lenticels and black patches.</summary>
        private static Texture2D BirchBark()
        {
            if (_birch != null)
                return _birch;
            const int w = 256, h = 512;
            var px = new Color32[w * h];
            var rng = new Random(91);
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    float n = Col.Noise(x * 0.05f, y * 0.012f) * 0.5f + 0.5f;
                    float v = 0.86f + 0.08f * n;
                    px[y * w + x] = new Color(v, v * 0.985f, v * 0.94f);
                }
            // lenticels: thin horizontal dashes
            for (int k = 0; k < 420; k++)
            {
                int cx = rng.Next(w), cy = rng.Next(h), len = 6 + rng.Next(26);
                float dark = 0.18f + (float)rng.NextDouble() * 0.25f;
                for (int dx = 0; dx < len; dx++)
                    for (int dy = 0; dy < 2; dy++)
                        px[((cy + dy) % h) * w + (cx + dx) % w] = new Color(dark, dark * 0.95f, dark * 0.9f);
            }
            // black patches round old branches
            for (int k = 0; k < 18; k++)
            {
                int cx = rng.Next(w), cy = rng.Next(h), rx = 6 + rng.Next(18), ry = 3 + rng.Next(8);
                for (int dy = -ry; dy <= ry; dy++)
                    for (int dx = -rx; dx <= rx; dx++)
                    {
                        float e = dx * dx / (float)(rx * rx) + dy * dy / (float)(ry * ry);
                        if (e > 1f || Col.Noise((cx + dx) * 0.3f, (cy + dy) * 0.3f) > 0.4f + e * 0.3f)
                            continue;
                        px[((cy + dy + h) % h) * w + (cx + dx + w) % w] = new Color(0.08f, 0.07f, 0.06f);
                    }
            }
            _birch = new Texture2D(w, h, TextureFormat.RGBA32, true) { name = "BirchBark", wrapMode = TextureWrapMode.Repeat, anisoLevel = 8 };
            _birch.SetPixels32(px);
            _birch.Apply(true);
            _birch.Compress(true);
            _birch.Apply(true, true);
            return _birch;
        }

        private Material? GrassMaterial()
        {
            if (_grassMat != null)
                return _grassMat;
            var cards = Load("grass_medium_01", "cards", GrassCutoff);
            if (cards == null)
                return null;
            _grassMat = HdLook.Ready(new Material(FindShader("FS/GrassCard")) { name = "GrassCards", enableInstancing = true, mainTexture = cards });
            _grassMat.SetTexture("_Noise", ProcTextures.NoiseField);
            _grassMat.SetVector("_CardMean", Mean(cards));   // already linear: through SetColor the meadow came out glaring yellow
            string info = Path.Combine(GroundLayers.Dir("grass_medium_01"), "info.json");
            if (File.Exists(info))
            {
                var j = Newtonsoft.Json.Linq.JObject.Parse(File.ReadAllText(info));
                if (j["cells"] is Newtonsoft.Json.Linq.JArray cells)
                {
                    var hgt = new Vector4(0.5f, 0.5f, 0.5f, 0.5f);
                    var wid = Vector4.one;
                    for (int i = 0; i < Math.Min(4, cells.Count); i++)
                    {
                        hgt[i] = (float?)cells[i]["height"] ?? 0.5f;
                        wid[i] = (float?)cells[i]["width"] ?? 1f;
                    }
                    _grassMat.SetVector("_CellHeight", hgt);
                    _grassMat.SetVector("_CellWidth", wid);
                }
            }
            return _grassMat;
        }

        // ---------------------------------------------------------------- the meadow round the angler
        private static float Hash(int x, int z, int k)
        {
            unchecked
            {
                uint h = (uint)(x * 374761393 + z * 668265263 + k * 1442695041);
                h = (h ^ (h >> 13)) * 1274126177u;
                h ^= h >> 16;
                return (h & 0xFFFFFF) / (float)0xFFFFFF;
            }
        }

        /// <summary>Within this distance of the angler the meadow gets a second clump in every cell (stage 4b: the
        /// prototype's meadow was thin at the feet; ~6 k more clumps, 36 k triangles).</summary>
        private static float DenseRadius => Settings.Plants >= 2 ? 15f : 0f;

        private static (List<Matrix4x4>, List<Vector4>) GrassField(Lake lake, Vector2 centre, float radius, float spacing, float dense)
        {
            var m = new List<Matrix4x4>(12288);
            var c = new List<Vector4>(12288);
            int x0 = Mathf.FloorToInt((centre.x - radius) / spacing), x1 = Mathf.CeilToInt((centre.x + radius) / spacing);
            int z0 = Mathf.FloorToInt((centre.y - radius) / spacing), z1 = Mathf.CeilToInt((centre.y + radius) / spacing);

            for (int iz = z0; iz <= z1; iz++)
                for (int ix = x0; ix <= x1; ix++)
                {
                    float cx = (ix + 0.5f) * spacing - centre.x, cz = (iz + 0.5f) * spacing - centre.y;
                    int samples = cx * cx + cz * cz < dense * dense ? 2 : 1;
                    for (int k = 0; k < samples; k++)
                    {
                        // the second clump on its own hashes (another place in the cell, size, turn and atlas cell)
                        int hx = ix + k * 7919, hz = iz - k * 104729;
                        float x = (ix + Hash(hx, hz, 1)) * spacing, z = (iz + Hash(hx, hz, 2)) * spacing;
                        float d = new Vector2(x - centre.x, z - centre.y).magnitude;
                        if (d > radius)
                            continue;
                        float edge = Mathf.Clamp01((d - radius * 0.55f) / (radius * 0.45f));
                        if (Hash(hx, hz, 3) < edge * 0.75f)
                            continue;
                        float h = lake.HeightAt(x, z);
                        if (h < .075f || Lake.OnPier(x, z) || lake.PathDistance(x, z) < 1.1f || lake.PadDistance(x, z) < 0.5f || lake.CobbleAt(x, z, h) > 0.3f)
                            continue;
                        float slope = MathF.Abs(lake.HeightAt(x + 0.6f, z) - h) + MathF.Abs(lake.HeightAt(x, z + 0.6f) - h);
                        if (slope > 0.55f)
                            continue;
                        var col = lake.ColorAt(x, z, h);
                        var g = lake.GroundAt(x, z, h);
                        // Damp banks mix open gravel with islands of sedge,
                        // even where the terrain splat is predominantly sand.
                        float patch = Mathf.Clamp01(.52f + lake.NoiseAt(x * 29f + 84f, z * 29f - 18f)
                            + .44f * lake.NoiseAt(x * 65f, z * 65f));
                        bool bank = h < 1.45f && g.Path < .3f && g.Bed < .6f;
                        if (bank)
                        {
                            float cover = Mathf.SmoothStep(.06f, .97f, patch) * Mathf.InverseLerp(.075f, .29f, h);
                            if (Hash(hx, hz, 8) > cover) continue;
                        }
                        else if (col.G < col.R * 1.02f || col.G < col.B ||
                            (1f - g.Sand - g.Path - g.Forest - g.Bed < .5f && (g.Forest < .4f || Hash(hx, hz, 8) > .2f)))
                            continue;
                        float s = (0.7f + 0.6f * Hash(hx, hz, 4)) * (1f - edge * 0.5f) * (k == 1 ? 0.85f : 1f);
                        float bladeHeight = s * (0.8f + 0.5f * Hash(hx, hz, 6));
                        if (lake.HasAuthoredHabitats)
                        {
                            float heightFactor = 0.85f + 0.5f * lake.WetlandAt(x, z);
                            float pathEdge = Mathf.InverseLerp(1.1f, 3f, lake.PathDistance(x, z));
                            bladeHeight *= heightFactor * Mathf.Lerp(0.5f, 1f, pathEdge);
                        }
                        float habitat=.5f;
                        if (!LegacyMeadow)
                        {
                            float shade=Mathf.Clamp01(g.Forest+.28f*slope);
                            float aspect=Mathf.Clamp((h-lake.HeightAt(x,z-.55f))*.8f,-.2f,.2f);
                            float moisture=Mathf.Clamp01((bank ? .65f : .25f)+.28f*shade+.33f*(patch-.5f)-aspect);
                            float cover=Mathf.Clamp01(.76f+.38f*patch+.17f*moisture-.26f*slope);
                            if (Hash(hx,hz,31)>cover) continue;
                            bladeHeight*=Mathf.Lerp(.78f,1.36f,.54f*moisture+.46f*patch);
                            habitat=Mathf.Clamp01(.64f*moisture+.36f*patch);
                            bladeHeight*=Mathf.Lerp(.72f,1.11f,Hash(hx,hz,22));
                            s*=Mathf.Lerp(.98f,1.22f,patch);
                        }
                        m.Add(Matrix4x4.TRS(new Vector3(x, h - 0.02f, z), Quaternion.Euler(0f, Hash(hx, hz, 5) * 360f, 0f), new Vector3(s, bladeHeight, s)));
                        float tone = (Hash(hx, hz, 7) - 0.5f) * 0.12f;
                        var lin = Col.Lin(new Color(col.R * 1.05f + tone, col.G * 1.08f + tone, col.B + tone * 0.5f));

                        c.Add(new Vector4(lin.r, lin.g, lin.b, habitat));
                    }
                }
            return (m, c);
        }

        /// <summary>Clumps in the meadow round the angler now (smoke diagnostics).</summary>
        internal int GrassClumps
        {
            get
            {
                int n = 0;
                foreach (var cell in _grassCells)
                    foreach (int k in cell.Counts)
                        n += k;
                return n;
            }
        }

        private void UpdateGrass(Vector3 eye)
        {
            float radius = GrassRadius;
            if (radius <= 0f || _lake == null)
                return;
            var mat = GrassMaterial();
            if (mat == null)
                return;
            if (_grassJob != null)
            {
                if (!_grassJob.IsCompleted)
                    return;
                if (_grassJob.Exception == null)
                {
                    var (m, c) = _grassJob.Result;
                    _cards ??= Plants.MeadowCards();

                    var list = new List<Item>(m.Count);
                    for (int i = 0; i < m.Count; i++)
                        list.Add(new Item(0, m[i], c[i]));
                    // Reuse the same clumps. Cull cells independently, with room for wind and tall tips.
                    _grassCells.Clear();
                    var tiles = new Dictionary<(int,int),List<Item>>();
                    foreach(var item in list)
                    {
                        Vector3 point=item.M.GetColumn(3);
                        var key=(Mathf.FloorToInt(point.x/10f),Mathf.FloorToInt(point.z/10f));
                        if(!tiles.TryGetValue(key,out var tile)) tiles[key]=tile=new List<Item>(1023);
                        tile.Add(item);
                    }
                    foreach(var tile in tiles.Values)
                    {
                        var cell=new Batch { Near=_cards, Mat=mat, Range=radius+5f, MaxRange=radius+5f, Shadows=false };
                        Fill(cell,tile);
                        cell.Box.Expand(1.2f);
                        _grassCells.Add(cell);
                    }
                    _bladeCells.Clear();
                    if (BladeRange>0f)
                    {
                        // Only the inner disc and a movement guard band need geometric blades.
                        float limit=BladeRange+Mathf.Min(radius*.25f,4f)+1.5f;
                        var cells=new Dictionary<(int,int),List<Item>>();
                        foreach(var it in list)
                        {
                            Vector3 pos=it.M.GetColumn(3);
                            if ((new Vector2(pos.x,pos.z)-_grassCentre).sqrMagnitude>limit*limit) continue;
                            var key=(Mathf.FloorToInt(pos.x*.25f),Mathf.FloorToInt(pos.z*.25f));
                            if(!cells.TryGetValue(key,out var cell)) cells[key]=cell=new List<Item>(128);
                            cell.Add(it);
                        }
                        _bladeMesh??=Plants.MeadowBlades();
                        foreach(var cell in cells.Values)
                        {
                            var blades=new Batch{Near=_bladeMesh,Mat=mat,Range=radius+4f,MaxRange=radius+4f,Shadows=false};
                            Fill(blades,cell);
                            blades.Box.Expand(.72f);
                            _bladeCells.Add(blades);
                        }
                    }
                }
                _grassJob = null;
            }
            var here = new Vector2(eye.x, eye.z);
            if ((here - _grassCentre).magnitude < (LegacyMeadow ? radius*.25f : Mathf.Min(4f,radius*.25f)))
                return;
            _grassCentre = here;
            var lake = _lake;
            float spacing = (Settings.Plants >= 3 ? 0.42f : 0.5f) * 0.78f;
            float dense=Mathf.Min(DenseRadius,radius*.6f);
            _grassJob = Task.Run(() => GrassField(lake, here, radius, spacing,dense));
        }

        // ---------------------------------------------------------------- drawing
        private void LateUpdate()
        {
            if (!Ready)
                return;
            var cam = Camera.main;
            if (cam == null)
                return;
            var eye = cam.transform.position;
            _mainCamera = cam;
            // where the crowns stop casting shadows (the bark shader shades the trunks beyond it itself)
            Shader.SetGlobalFloat(TreeShadowReachId, QualitySettings.shadows == ShadowQuality.Disable ? 0f : ShadowReach);
            Shader.SetGlobalFloat(FarTreeEndId, FarTreeRange);
            Shader.SetGlobalFloat(CanopyLodId,LegacyMeadow ? 0f : 1f);
            GeometryUtility.CalculateFrustumPlanes(cam, _planes);
            GroundClear.Push(eye);
            UpdateGrass(eye);
            foreach (var g in _farGroups)
                DrawGroup(g, eye);
            foreach (var b in _batches)
                Draw(b, eye);
            Shader.SetGlobalFloat(BladeRangeId,_bladeCells.Count==0 ? 0f : BladeRange);
            if (_grassCells.Count>0 && !DebugNoGrass && GrassRadius>0)
            {
                foreach(var cell in _grassCells) Draw(cell,eye);
                float reach2=BladeRange*BladeRange;
                foreach(var blades in _bladeCells)
                {
                    // The blend is horizontal, including on slopes or with an elevated camera.
                    var test=new Vector3(eye.x,blades.Box.center.y,eye.z);
                    if(blades.Box.SqrDistance(test)<reach2) Draw(blades,eye);
                }
            }
        }

        private void DrawGroup(FarGroup g, Vector3 eye)
        {
            g.Active = MergeFar && !OnlyModels && !DebugNoFar && (g.Tag & DebugSkip) == 0 && AllFar(g, eye);
            if (!g.Active || !GeometryUtility.TestPlanesAABB(_planes, g.Box))
                return;
            var only = DebugMainOnly ? _mainCamera : null;
            int layer = g.Tag != 0 ? HorizonLayer : Backdrop.Layer;
            for (int i = 0; i < g.Chunks.Count; i++)
                Graphics.DrawMeshInstanced(g.Far, 0, g.Mat, g.Chunks[i], g.Counts[i], g.Props[i], ShadowCastingMode.Off, true, layer, only);
            if (Stats != null)
            {
                StatsBatches++;
                StatsCalls += g.Chunks.Count;
                string key = $"{g.Far.name}/{g.Mat.name}/far group";
                if (StatsCallsBy != null) { StatsCallsBy.TryGetValue(key, out int calls); StatsCallsBy[key] = calls + g.Chunks.Count; }
                Stats.TryGetValue(key, out var st);
                long n = 0;
                foreach (int c in g.Counts) n += c;
                Stats[key] = (st.Instances + n, st.Triangles + n * (long)(g.Far.GetIndexCount(0) / 3), false);
            }
        }

        private void Draw(Batch b, Vector3 eye)
        {
            if (b.Group is { Active: true })
                return;
            if ((b.Tag & DebugSkip) != 0)
                return;
            if (!GeometryUtility.TestPlanesAABB(_planes, b.Box))
                return;
            float d = Mathf.Sqrt(b.Box.SqrDistance(eye));
            if (b.MinRange > 0f && (b.Box.center - eye).magnitude + b.Box.extents.magnitude < b.MinRange)
                return;
            bool near = d < b.Range;
            if (!near && (b.Far == null || d > b.MaxRange))
                return;
            if (OnlyModels && !b.CloseModel)
                return;
            bool mid = !near && b.Mid != null && d < b.MidRange;
            if (DebugNoFar && !near && b.Tag == 0 || DebugNoModels && b.CloseModel)
                return;
            var mesh = near ? b.Near : mid ? b.Mid! : b.Far!;
            if (b.CloseModel) CloseDrawn++;
            var shadows = near && b.Shadows && d < ShadowReach ? ShadowCastingMode.On : ShadowCastingMode.Off;
            var proxy = shadows == ShadowCastingMode.On ? b.ShadowNear : null;
            if (proxy != null)
                shadows = ShadowCastingMode.Off;
            if (DebugNoShadows || DebugNoShadowKey != null && (mesh.name + "/" + b.Mat.name + (b.CloseModel ? "/model" : "")).Contains(DebugNoShadowKey))
            {
                shadows = ShadowCastingMode.Off;
                proxy = null;
            }
            var only = DebugMainOnly ? _mainCamera : null;
            // a close model's thinner copy in the lake's mirror: the full model on the layer the mirror leaves out, the
            // copy on the layer only the mirror draws (MirrorLite off: the full model in both, as before)
            var mirror = near && MirrorLite && !DebugMainOnly ? b.MirrorNear : null;
            int nearLayer = mirror != null ? NoMirrorLayer : 0;
            for (int i = 0; i < b.Chunks.Count; i++)
            {
                // the far and horizon levels on the backdrop's layer: the camera's view distance (layerCullDistances, 350 m
                // on the short view) cut whole far cells off; the forest keeps its own ranges
                Graphics.DrawMeshInstanced(mesh, 0, b.Mat, b.Chunks[i], b.Counts[i], b.Props[i], shadows, true,
                    near ? nearLayer : b.Tag != 0 ? HorizonLayer : Backdrop.Layer, only);
                if (proxy != null)
                    Graphics.DrawMeshInstanced(proxy, 0, b.Mat, b.Chunks[i], b.Counts[i], b.Props[i], ShadowCastingMode.ShadowsOnly, false, 0, only);
                if (mirror != null)
                    Graphics.DrawMeshInstanced(mirror, 0, b.Mat, b.Chunks[i], b.Counts[i], b.Props[i], ShadowCastingMode.Off, false, MirrorOnlyLayer);
            }
            if (Stats != null)
            {
                StatsBatches++;
                int callsHere = b.Chunks.Count * (1 + (proxy != null ? 1 : 0) + (mirror != null ? 1 : 0));
                StatsCalls += callsHere;
                string key = $"{mesh.name}/{b.Mat.name}/{(near ? "near" : mid ? "mid" : "far")}{(b.CloseModel ? "/model" : "")}";
                if (StatsCallsBy != null) { StatsCallsBy.TryGetValue(key, out int calls); StatsCallsBy[key] = calls + callsHere; }
                Stats.TryGetValue(key, out var st);
                long n = 0;
                foreach (int c in b.Counts) n += c;
                Stats[key] = (st.Instances + n, st.Triangles + n * (long)(mesh.GetIndexCount(0) / 3), shadows == ShadowCastingMode.On);
            }
        }
    }

    /// <summary>
    /// The ground kept clear of the meadow grass, reeds and small plants (the user: grass came up through the boats).
    /// Things lying on the ground register their footprints when they are placed (the canoe, camp gear, logs, shore
    /// stones, the campfires); the rowboat's hull is followed every frame wherever it is rowed or moored. The nearest
    /// <see cref="Max"/> to the camera go to the shaders as globals: FS/GrassCard and FS/Plant (FSNature.hlsl
    /// fs_groundKeep) fold a clump whose foot stands in a footprint into a point. No allocation per frame.
    /// </summary>
    public static class GroundClear
    {
        /// <summary>The shaders' array size (FS_CLEAR_MAX in FSNature.hlsl).</summary>
        public const int Max = 32;

        private struct Spot
        {
            public Vector2 Centre, Right, Half;
            public float Round;
        }

        private static readonly List<Spot> Fixed = new();
        private static readonly Vector4[] Places = new Vector4[Max], Sizes = new Vector4[Max];
        private static readonly int PlacesId = Shader.PropertyToID("_GroundClear"), SizesId = Shader.PropertyToID("_GroundClearSize"),
            CountId = Shader.PropertyToID("_GroundClearCount");
        private static float[] _distances = Array.Empty<float>();
        private static int[] _chosen = new int[Max];
        private static int _chosenCount, _version, _chosenVersion = -1;
        private static Vector3 _chosenAt = new(1e9f, 0f, 0f);
        private static Transform? _hull;
        private static Vector2 _hullHalf;

        /// <summary>The footprints registered so far (smoke diagnostics).</summary>
        public static int Count => Fixed.Count;

        /// <summary>Forgets the placed things' footprints (a map is about to be dressed again); the followed hull stays.</summary>
        public static void ClearFixed()
        {
            Fixed.Clear();
            _version++;
        }

        /// <summary>Keeps the plants off a hull wherever it goes: its middle, half its beam and half its length (local x, z).</summary>
        public static void Follow(Transform hull, float halfBeam, float halfLength)
        {
            _hull = hull;
            _hullHalf = new Vector2(halfBeam, halfLength);
        }

        /// <summary>A footprint by its middle, yaw (degrees), half width (along its x), half length (along its z) and
        /// roundness (0 a box, 1 an ellipse).</summary>
        public static void Add(Vector3 centre, float yawDegrees, float halfWidth, float halfLength, float round)
        {
            if (halfWidth < 0.05f || halfLength < 0.05f)
                return;
            float a = yawDegrees * Mathf.Deg2Rad;
            Fixed.Add(new Spot { Centre = new Vector2(centre.x, centre.z), Right = new Vector2(Mathf.Cos(a), -Mathf.Sin(a)),
                Half = new Vector2(halfWidth, halfLength), Round = round });
            _version++;
        }

        /// <summary>
        /// A placed thing's footprint from its meshes (their boxes in the holder's frame, so a turned canoe keeps its
        /// narrow outline), grown by <paramref name="pad"/> metres. Only what lies on the ground: parts higher than
        /// <paramref name="maxFoot"/> above the holder's foot are left out (a table top, a roof).
        /// </summary>
        public static void Add(Transform holder, float pad = 0.08f, float round = 0.6f, float maxFoot = 0.6f)
        {
            var box = new Bounds();
            bool any = false;
            var toHolder = holder.worldToLocalMatrix;
            foreach (var mf in holder.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.sharedMesh == null)
                    continue;
                var mb = mf.sharedMesh.bounds;
                var m = toHolder * mf.transform.localToWorldMatrix;
                for (int k = 0; k < 8; k++)
                {
                    var p = m.MultiplyPoint3x4(mb.center + Vector3.Scale(mb.extents,
                        new Vector3((k & 1) == 0 ? -1f : 1f, (k & 2) == 0 ? -1f : 1f, (k & 4) == 0 ? -1f : 1f)));
                    if (!any) { box = new Bounds(p, Vector3.zero); any = true; }
                    else box.Encapsulate(p);
                }
            }
            if (!any || box.min.y > maxFoot)
                return;
            var scale = holder.lossyScale;
            var centre = holder.TransformPoint(new Vector3(box.center.x, 0f, box.center.z));
            Add(centre, holder.eulerAngles.y, box.extents.x * Mathf.Abs(scale.x) + pad, box.extents.z * Mathf.Abs(scale.z) + pad, round);
        }

        /// <summary>Sends the hull and the nearest footprints to the shaders (each frame: the hull moves).</summary>
        public static void Push(Vector3 eye)
        {
            int n = 0;
            if (_hull != null && _hull.gameObject.activeInHierarchy)
            {
                var p = _hull.position;
                var r = _hull.right;
                var right = new Vector2(r.x, r.z);
                right = right.sqrMagnitude > 1e-6f ? right.normalized : Vector2.right;
                Places[0] = new Vector4(p.x, p.z, right.x, right.y);
                Sizes[0] = new Vector4(_hullHalf.x, _hullHalf.y, 1f, 0f);
                n = 1;
            }
            // the nearest fixed footprints, chosen again after a few metres of walking or a change in the list
            if (_chosenVersion != _version || (eye - _chosenAt).sqrMagnitude > 9f)
                Choose(eye, Max - 1);
            for (int i = 0; i < _chosenCount && n < Max; i++)
            {
                var s = Fixed[_chosen[i]];
                Places[n] = new Vector4(s.Centre.x, s.Centre.y, s.Right.x, s.Right.y);
                Sizes[n] = new Vector4(s.Half.x, s.Half.y, s.Round, 0f);
                n++;
            }
            Shader.SetGlobalVectorArray(PlacesId, Places);
            Shader.SetGlobalVectorArray(SizesId, Sizes);
            Shader.SetGlobalFloat(CountId, n);
        }

        private static void Choose(Vector3 eye, int count)
        {
            _chosenVersion = _version;
            _chosenAt = eye;
            int total = Fixed.Count;
            if (_distances.Length < total)
                _distances = new float[Mathf.NextPowerOfTwo(total)];
            for (int i = 0; i < total; i++)
            {
                var c = Fixed[i].Centre;
                _distances[i] = (c.x - eye.x) * (c.x - eye.x) + (c.y - eye.z) * (c.y - eye.z);
            }
            // a partial selection: the nearest first (a few hundred footprints at most, chosen every few metres)
            _chosenCount = 0;
            for (int k = 0; k < count && k < total; k++)
            {
                int best = -1;
                for (int i = 0; i < total; i++)
                    if (_distances[i] >= 0f && (best < 0 || _distances[i] < _distances[best]))
                        best = i;
                if (best < 0)
                    break;
                _chosen[_chosenCount++] = best;
                _distances[best] = -1f;
            }
        }
    }
}

using System;
using System.Collections.Generic;
using FishingSim.Data;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// Project Precision's lures in the game (BaitData.Model "factory/lure_*", tools/equipment_factory cad/lure_*.py, the
    /// game export of efactory/lure_game.py): four GLBs per geometry (hero, _lod1, _lod2, _lod3) at their real size in
    /// metres, the baked parts' materials named &lt;Part&gt;_&lt;finish&gt; (the colours in pictures), the small parts'
    /// game_&lt;finish&gt; (hook, rings, eyes: plain factors). A colourway swaps the baked parts' pictures
    /// (factory/lure_textures/&lt;id&gt;/&lt;key&gt;/&lt;Part&gt;_albedo[_lodN].png and _orm) and the small parts' factors on
    /// the same model; the json beside the hero (tools/unity/factory_lures.py --models) lists them.
    /// </summary>
    public static class FactoryLure
    {
        public const string Prefix = "factory/lure_";

        public static bool Is(string? id) => id != null && id.StartsWith(Prefix, StringComparison.Ordinal);

        /// <summary>The lure's factory model when its file is there, else null.</summary>
        public static string? ModelOf(BaitData? bait) =>
            bait != null && Is(bait.Model) && ShownGear.Has(bait.Model) ? bait.Model : null;

        private static readonly string[] Suffix = { "", "_lod1", "_lod2", "_lod3" };

        private static readonly int[] Identity = { 0, 1, 2, 3 };

        /// <summary>
        /// Which level each of the four LOD slots shows (json "lod_map", tools/unity/factory_lures.py LOD_MAP): a level
        /// that fails the factory's LOD check at the sizes its slot is drawn at is replaced by the last finer one that
        /// passes, or the hero (a pilker shows its hero to the end: a lure is a few thousand triangles, a visible flaw is
        /// not worth them). Without the entry every slot its own level.
        /// </summary>
        public static int[] MapOf(string id) => InfoOf(id)?.LodMap ?? Identity;

        /// <summary>The LODGroup's level count: the slots that show a different level from the slot before.</summary>
        public static int LodCountOf(string id)
        {
            var map = MapOf(id);
            int n = 1;
            for (int i = 1; i < map.Length; i++)
                if (map[i] != map[i - 1])
                    n++;
            return n;
        }

        /// <summary>The ids of the levels the lure shows (hero first).</summary>
        public static IEnumerable<string> Levels(string id)
        {
            var map = MapOf(id);
            for (int i = 0; i < map.Length; i++)
                if (i == 0 || map[i] != map[i - 1])
                    yield return id + Suffix[map[i]];
        }

        /// <summary>Starts loading every level it shows (hero first).</summary>
        public static void Start(string id, bool lods = true)
        {
            ModelLibrary.Start(id);
            if (lods)
                foreach (var level in Levels(id))
                    ModelLibrary.Start(level);
        }

        /// <summary>Every level asked for is loaded or known missing, and the hero is there.</summary>
        public static bool Ready(string id, bool lods = true)
        {
            if (!ModelLibrary.Has(id))
                return false;
            if (lods)
                foreach (var level in Levels(id))
                    if (!ModelLibrary.Settled(level))
                        return false;
            return true;
        }

        private sealed class Colourway
        {
            public string? Textures;
            public readonly Dictionary<string, (Color colour, float metallic, float roughness)> Factors = new();
        }

        private sealed class Info
        {
            public readonly List<string> BakedParts = new();
            public readonly Dictionary<string, Colourway> Colourways = new(StringComparer.Ordinal);
            public float LengthMm;
            public int[]? LodMap;
        }

        private static readonly Dictionary<string, Info?> Infos = new(StringComparer.Ordinal);

        private static Info? InfoOf(string id)
        {
            if (Infos.TryGetValue(id, out var info))
                return info;
            info = null;
            try
            {
                if (ModelLibrary.Json(id) is { } text)
                {
                    var j = JObject.Parse(text);
                    info = new Info { LengthMm = j.Value<float?>("length_mm") ?? 0f };
                    if (j["lod_map"] is JArray map && map.Count == 4)
                    {
                        info.LodMap = new int[4];
                        for (int i = 0; i < 4; i++)
                            info.LodMap[i] = Mathf.Clamp((int)map[i], 0, i);
                    }
                    if (j["baked_parts"] is JArray parts)
                        foreach (var p in parts)
                            info.BakedParts.Add((string)p!);
                    if (j["colourways"] is JArray cws)
                        foreach (var c in cws)
                        {
                            var cw = new Colourway { Textures = (string?)c["textures"] };
                            if (c["factors"] is JObject factors)
                                foreach (var kv in factors)
                                {
                                    var f = (JObject)kv.Value!;
                                    var bc = f["base_colour"] as JArray;
                                    var colour = bc != null && bc.Count >= 3
                                        ? new Color((float)bc[0], (float)bc[1], (float)bc[2], bc.Count > 3 ? (float)bc[3] : 1f)
                                        : Color.white;
                                    cw.Factors[kv.Key] = (colour, f.Value<float?>("metallic") ?? 0f, f.Value<float?>("roughness") ?? 0.5f);
                                }
                            info.Colourways[(string)c["key"]!] = cw;
                        }
                }
            }
            catch (Exception e)
            {
                Debug.LogWarning($"FactoryLure {id}: {e.Message}");
                info = null;
            }
            Infos[id] = info;
            return info;
        }

        /// <summary>The lure's length in metres from its json (0 when unknown).</summary>
        public static float LengthOf(string id) => (InfoOf(id)?.LengthMm ?? 0f) * 0.001f;

        /// <summary>Destroys the colourway's material copies with the lure.</summary>
        private sealed class OwnedMaterials : MonoBehaviour
        {
            public readonly List<Material> Materials = new();

            private void OnDestroy()
            {
                foreach (var m in Materials)
                    if (m != null)
                        UnityEngine.Object.Destroy(m);
            }
        }

        /// <summary>
        /// The lure dressed in <paramref name="colourway"/>: with <paramref name="lods"/> every loaded level under one
        /// LODGroup (a 9 cm lure: hero within ~1.3 m, LOD1 ~4 m, LOD2 ~13 m, LOD3 beyond, culled at about 1 px), else the
        /// hero alone. Null while the hero is not loaded.
        /// </summary>
        public static GameObject? Spawn(string id, string? colourway, Transform? parent, bool lods = true)
        {
            if (!ModelLibrary.Has(id))
                return null;
            var root = new GameObject(id + (string.IsNullOrEmpty(colourway) ? "" : "#" + colourway));
            root.transform.SetParent(parent, false);
            var owned = root.AddComponent<OwnedMaterials>();
            var info = InfoOf(id);
            Colourway? cw = null;
            if (info != null && !string.IsNullOrEmpty(colourway))
                info.Colourways.TryGetValue(colourway!, out cw);
            var levels = new List<LOD>();
            // each slot is drawn down to its height on the screen; a slot showing the same level as the one before (the
            // lod_map) or whose level is missing lengthens that one's range, so its model is spawned once
            float[] heights = { 0.06f, 0.02f, 0.006f, 0.0008f };
            var map = MapOf(id);
            int shown = -1;
            for (int slot = 0; slot < (lods ? Suffix.Length : 1); slot++)
            {
                int level = map[slot];
                if (level != shown && level > 0 && !ModelLibrary.Has(id + Suffix[level]))
                    level = shown;
                if (level == shown && levels.Count > 0)
                {
                    levels[levels.Count - 1] = new LOD(heights[slot], levels[levels.Count - 1].renderers);
                    continue;
                }
                var model = ModelLibrary.Spawn(id + Suffix[level], root.transform);
                if (model == null)
                    continue;
                shown = level;
                model.name = "L" + level;
                var renderers = model.GetComponentsInChildren<Renderer>(true);
                if (cw != null && info != null)
                    Dress(renderers, info, cw, level, owned.Materials);
                if (lods)
                    levels.Add(new LOD(heights[slot], renderers));
            }
            if (lods && levels.Count > 0)
            {
                var group = root.AddComponent<LODGroup>();
                group.SetLODs(levels.ToArray());
                group.RecalculateBounds();
            }
            return root;
        }

        private static readonly string[] AlbedoProps = { "baseColorTexture", "_BaseColorMap", "_BaseMap" };
        private static readonly string[] OrmProps = { "metallicRoughnessTexture", "_MaskMap", "_MetallicGlossMap" };
        private static readonly string[] ColourProps = { "baseColorFactor", "_BaseColor", "_Color" };
        private static readonly string[] MetalProps = { "metallicFactor", "_Metallic" };
        private static readonly string[] RoughProps = { "roughnessFactor", "_Roughness" };

        private static void Dress(Renderer[] renderers, Info info, Colourway cw, int level, List<Material> owned)
        {
            foreach (var r in renderers)
            {
                var shared = r.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < shared.Length; i++)
                {
                    var m = shared[i];
                    if (m == null)
                        continue;
                    string name = m.name.Replace(" (Instance)", "");
                    Material? copy = null;
                    if (cw.Textures != null)
                        foreach (var part in info.BakedParts)
                        {
                            if (!name.StartsWith(part + "_", StringComparison.Ordinal))
                                continue;
                            var albedo = Picture(cw.Textures, part + "_albedo", level, false);
                            var orm = Picture(cw.Textures, part + "_orm", level, true);
                            copy = new Material(m) { name = name + "#" + level };
                            if (albedo != null) SetTexture(copy, AlbedoProps, albedo);
                            if (orm != null) SetTexture(copy, OrmProps, orm);
                            break;
                        }
                    if (name.StartsWith("game_", StringComparison.Ordinal))
                    {
                        string key = name.Substring(5);
                        // a far variant (game_<key>_far, the LODs' rougher hook): its key's colour and metal, the
                        // roughness no smoother than the GLB's own (the colourway manifests before 0.8.1 gave it grey)
                        bool far = key.EndsWith("_far", StringComparison.Ordinal);
                        if (far && cw.Factors.TryGetValue(key.Substring(0, key.Length - 4), out var near))
                        {
                            float own = 0f;
                            foreach (var p in RoughProps)
                                if (m.HasProperty(p)) { own = m.GetFloat(p); break; }
                            cw.Factors[key] = (near.colour, near.metallic, Mathf.Max(near.roughness, own));
                        }
                        if (cw.Factors.TryGetValue(key, out var f))
                        {
                            copy = new Material(m) { name = name + "#" + level };
                            foreach (var p in ColourProps)
                                if (copy.HasProperty(p)) { copy.SetColor(p, f.colour); break; }
                            foreach (var p in MetalProps)
                                if (copy.HasProperty(p)) copy.SetFloat(p, f.metallic);
                            foreach (var p in RoughProps)
                                if (copy.HasProperty(p)) copy.SetFloat(p, f.roughness);
                        }
                    }
                    if (copy != null)
                    {
                        owned.Add(copy);
                        shared[i] = copy;
                        changed = true;
                    }
                }
                if (changed)
                    r.sharedMaterials = shared;
            }
        }

        private static void SetTexture(Material m, string[] props, Texture t)
        {
            foreach (var p in props)
                if (m.HasProperty(p))
                {
                    m.SetTexture(p, t);
                    return;
                }
        }

        /// <summary>The colourway's picture for this level: &lt;name&gt;_lodN when the factory baked one (spoons and
        /// blades rebuilt on LOD2-3 have their own UVs), else the hero's.</summary>
        private static Texture2D? Picture(string folder, string name, int level, bool linear)
        {
            if (level > 0 && ModelLibrary.Picture($"{folder}/{name}_lod{level}", linear) is { } own)
                return own;
            return ModelLibrary.Picture($"{folder}/{name}", linear);
        }

        /// <summary>The hero's bounds in the lure root's frame (from its meshes' own bounds, whatever the root's pose).</summary>
        public static Bounds BoundsOf(GameObject lure)
        {
            var root = lure.transform;
            var hero = root.childCount > 0 ? root.GetChild(0) : root;
            var b = new Bounds();
            bool first = true;
            // the soft baits' bodies are skinned (SkinnedMeshRenderer, no MeshFilter): their mesh in the bind pose, the
            // lure as modelled (with MeshFilters only a soft bait measured its jig head alone, x0.35-0.54 of its length)
            var meshes = new List<(Mesh mesh, Transform at)>();
            foreach (var f in hero.GetComponentsInChildren<MeshFilter>(true))
                if (f.sharedMesh != null)
                    meshes.Add((f.sharedMesh, f.transform));
            foreach (var r in hero.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                if (r.sharedMesh != null)
                    meshes.Add((r.sharedMesh, r.transform));
            foreach (var (mesh, at) in meshes)
            {
                var mb = mesh.bounds;
                for (int i = 0; i < 8; i++)
                {
                    var corner = mb.center + Vector3.Scale(mb.extents, new Vector3((i & 1) == 0 ? -1 : 1, (i & 2) == 0 ? -1 : 1, (i & 4) == 0 ? -1 : 1));
                    var p = root.InverseTransformPoint(at.TransformPoint(corner));
                    if (first) { b = new Bounds(p, Vector3.zero); first = false; }
                    else b.Encapsulate(p);
                }
            }
            return b;
        }

        /// <summary>
        /// The nose in the lure root's frame: the hero's longest axis, pointing to the line tie (pt_LineTie). The tie is
        /// not always ahead of a centre point: on a jig it sits on top of the head, and spinners and spoons have no
        /// pt_CentreOfBody.
        /// </summary>
        public static Vector3 NoseOf(GameObject lure)
        {
            var b = BoundsOf(lure);
            var s = b.size;
            var axis = s.x >= s.y && s.x >= s.z ? Vector3.right : s.y >= s.z ? Vector3.up : Vector3.forward;
            var tie = TieOf(lure) - b.center;
            return Vector3.Dot(tie, axis) < 0f ? -axis : axis;
        }

        /// <summary>The line tie in the lure root's frame (the point the line holds), or the origin.</summary>
        public static Vector3 TieOf(GameObject lure)
        {
            var tie = ModelLibrary.Find(lure.transform, "pt_LineTie");
            return tie != null ? lure.transform.InverseTransformPoint(tie.position) : Vector3.zero;
        }
    }
}

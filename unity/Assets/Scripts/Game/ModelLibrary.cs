using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using GLTFast;
using UnityEngine;
using Object = UnityEngine.Object;

namespace FishingSim.Game
{
    /// <summary>
    /// The user's Meshy models (fish, buildings, rods, reels), the props and the people, read at run time by glTFast
    /// from StreamingAssets/Models (CI converts the game's .glb files there with tools/unity/convert_glb.py: WebP
    /// pictures become JPEG/PNG). Each model is loaded once into a hidden template (Preload, a coroutine) and copied
    /// from it (Spawn). Missing models give null, so the game falls back to its built shapes.
    /// </summary>
    public static class ModelLibrary
    {
        private static readonly Dictionary<string, GameObject?> Templates = new();
        private static readonly Dictionary<string, Task> Loading = new();
        private static readonly Dictionary<string, Bounds> BoundsCache = new();
        private static readonly List<GltfImport> Imports = new();
        private static readonly Dictionary<string, GltfImport> ImportOf = new();
        // the factory gear's copies alive and when each model was last asked for (Sweep releases the unused ones)
        private static readonly Dictionary<string, List<GameObject>> Live = new();
        private static readonly Dictionary<string, float> Touched = new();
        private static Transform? _cache;

        public static string Root => Path.Combine(Application.streamingAssetsPath, "Models");

        private static Transform Cache
        {
            get
            {
                if (_cache != null)
                    return _cache;
                var go = new GameObject("ModelCache");
                go.SetActive(false);
                Object.DontDestroyOnLoad(go);
                return _cache = go.transform;
            }
        }

        public static string FileOf(string id) => Path.Combine(Root, id + ".glb");

        /// <summary>Every model id in a folder of StreamingAssets/Models ("fish", "rods"...).</summary>
        public static List<string> IdsIn(string folder)
        {
            var list = new List<string>();
            string dir = Path.Combine(Root, folder);
            if (Directory.Exists(dir))
                foreach (var f in Directory.GetFiles(dir, "*.glb"))
                    list.Add(folder + "/" + Path.GetFileNameWithoutExtension(f));
            list.Sort(StringComparer.Ordinal);
            return list;
        }

        /// <summary>Loads the models not loaded yet (a coroutine: the game keeps drawing meanwhile).</summary>
        public static IEnumerator Preload(IEnumerable<string> ids)
        {
            var waiting = new List<Task>();
            foreach (var id in ids)
                if (Start(id) is { } t)
                    waiting.Add(t);
            foreach (var t in waiting)
                while (!t.IsCompleted)
                    yield return null;
        }

        /// <summary>Starts loading one model (null when it is loaded, missing or loading already).</summary>
        public static Task? Start(string id)
        {
            Touched[id] = Time.realtimeSinceStartup;
            if (Templates.ContainsKey(id))
                return null;
            if (Loading.TryGetValue(id, out var running))
                return running;
            if (!File.Exists(FileOf(id)))
            {
                Templates[id] = null;
                return null;
            }
            var task = Load(id);
            Loading[id] = task;
            return task;
        }

        private static async Task Load(string id)
        {
            GameObject? template = null;
            try
            {
                var bytes = await Task.Run(() => File.ReadAllBytes(FileOf(id)));
                var gltf = new GltfImport();
                // every model's pictures are kept readable for a moment: CompressPictures block-compresses them (the
                // factory's shared library excepted: ShareTextures keeps one copy of each for all the rods)
                var settings = new ImportSettings { AnimationMethod = AnimationMethod.Legacy, GenerateMipMaps = true, AnisotropicFilterLevel = 8,
                                                    TexturesReadable = Compresses(id) };
                if (await gltf.LoadGltfBinary(bytes, new Uri(FileOf(id)), settings))
                {
                    template = new GameObject(id);
                    template.transform.SetParent(Cache, false);
                    if (!await gltf.InstantiateMainSceneAsync(template.transform))
                    {
                        Object.Destroy(template);
                        template = null;
                    }
                    else
                    {
                        Imports.Add(gltf);   // keeps the meshes, pictures and materials alive
                        ImportOf[id] = gltf;
                        ReadDetailMaps(id, bytes, template);
                        if (id.StartsWith("factory/"))
                            ShareTextures(id, template, gltf);
                    }
                }
                else
                    Debug.LogWarning($"Model {id} could not be read");
            }
            catch (Exception e)
            {
                Debug.LogWarning($"Model {id}: {e.Message}");
            }
            if (template != null && Compresses(id))
                await CompressPictures(id, template);
            Templates[id] = template;
            Loading.Remove(id);
        }

        // the factory's shared texture library (StreamingAssets/Models/textures, referenced by every rod's glb): one GPU
        // copy per picture for all models, owned here (a model released does not take it with it)
        private static readonly Dictionary<string, Texture2D> SharedTextures = new();
        private static readonly string[] TextureSlots = { "_BaseColorMap", "_MainTex", "_BaseMap", "_NormalMap", "_BumpMap", "_MaskMap", "_MetallicGlossMap", "_OcclusionMap", "_EmissiveColorMap", "baseColorTexture", "normalTexture", "metallicRoughnessTexture", "occlusionTexture" };

        /// <summary>The factory textures in all the materials under <paramref name="template"/>: every picture (by its
        /// name, size and format) replaced by the library's one shared copy and the model's own copy freed at once (each
        /// rod's import read the same 30 pictures of 1024 px again: some 170 MB of VRAM per rod, seven anglers by the
        /// water held over a gigabyte of duplicates: 0.22.3).</summary>
        private static void ShareTextures(string id, GameObject template, GltfImport gltf)
        {
            // each picture named by its file (glTFast names them image_<n> by their place in this glb: image_3 was the cork
            // in one rod and something else in the next); a picture embedded in the glb (no file) is left to the model
            var root = gltf.GetSourceRoot();
            var named = new HashSet<Texture2D>();
            if (root?.Textures != null && root.Images != null)
                for (int i = 0; i < root.Textures.Count && i < gltf.TextureCount; i++)
                {
                    int image = root.Textures[i].GetImageIndex();
                    if (image < 0 || image >= root.Images.Count || string.IsNullOrEmpty(root.Images[image].uri) || gltf.GetTexture(i) is not { } tex)
                        continue;
                    tex.name = "factory:" + Path.GetFileNameWithoutExtension(root.Images[image].uri);
                    named.Add(tex);
                }
            int shared = 0, added = 0;
            var freed = new HashSet<Texture2D>();
            // the import's own materials too (the ones the anglers' tackle looks replaced on the renderers held their
            // copies: seven anglers kept seven of the cork's 2048 pictures, some 0.8 GB)
            var materials = new HashSet<Material>();
            foreach (var r in template.GetComponentsInChildren<Renderer>(true))
                foreach (var m in r.sharedMaterials)
                    if (m != null)
                        materials.Add(m);
            for (int i = 0; i < gltf.MaterialCount; i++)
                if (gltf.GetMaterial(i) is { } gm)
                    materials.Add(gm);
            foreach (var m in materials)
                {
                    if (m == null)
                        continue;
                    foreach (var slot in TextureSlots)
                    {
                        if (!m.HasProperty(slot) || m.GetTexture(slot) is not Texture2D t || !named.Contains(t) && !SharedTextures.ContainsValue(t))
                            continue;
                        string key = $"{t.name}|{t.width}|{t.graphicsFormat}|{t.mipmapCount}";
                        if (SharedTextures.TryGetValue(key, out var own) && own != null)
                        {
                            if (own == t)
                                continue;
                            m.SetTexture(slot, own);
                            freed.Add(t);
                            shared++;
                            continue;
                        }
                        // the library's own copy: a GPU copy of this one (its CPU side freed before the copy, which
                        // would otherwise upload over it)
                        // made from its TextureFormat (some graphics formats glTFast's pictures report cannot be made
                        // directly: "'87' is not supported for Sample usage")
                        bool linear = !UnityEngine.Experimental.Rendering.GraphicsFormatUtility.IsSRGBFormat(t.graphicsFormat);
                        var copy = new Texture2D(t.width, t.height, t.format, t.mipmapCount, linear)
                        {
                            name = t.name, wrapMode = t.wrapMode, filterMode = t.filterMode, anisoLevel = t.anisoLevel,
                        };
                        copy.Apply(false, true);
                        if (copy.graphicsFormat != t.graphicsFormat || copy.mipmapCount != t.mipmapCount)
                        {
                            Object.Destroy(copy);
                            continue;
                        }
                        Graphics.CopyTexture(t, copy);
                        SharedTextures[key] = copy;
                        m.SetTexture(slot, copy);
                        freed.Add(t);
                        added++;
                    }
                }
            foreach (var t in freed)
                if (t != null && !SharedTextures.ContainsValue(t))
                    Object.Destroy(t);
            if (shared + added > 0)
                Debug.Log($"MODELS {id}: {shared} pictures shared with the factory's other models, {added} new to the library ({SharedTextures.Count} in it)");
        }

        public static bool Has(string id) => Templates.TryGetValue(id, out var t) && t != null;

        /// <summary>The model is loaded or known to be missing (no longer loading).</summary>
        public static bool Settled(string id) => Templates.ContainsKey(id);

        /// <summary>How many of <paramref name="ids"/> are settled (loaded or missing), for the loading screen.</summary>
        public static int SettledCount(IReadOnlyList<string> ids)
        {
            int n = 0;
            foreach (var id in ids)
                if (Templates.ContainsKey(id) || !File.Exists(FileOf(id)))
                    n++;
            return n;
        }

        /// <summary>A copy of a loaded model, or null (not loaded or missing).</summary>
        public static GameObject? Spawn(string id, Transform? parent = null)
        {
            if (!Templates.TryGetValue(id, out var template) || template == null)
                return null;
            var go = Object.Instantiate(template, parent, false);
            go.name = id;
            go.SetActive(true);
            Touched[id] = Time.realtimeSinceStartup;
            if (Releasable(id))
            {
                if (!Live.TryGetValue(id, out var live))
                    Live[id] = live = new List<GameObject>();
                live.Add(go);
            }
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
            {
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                r.receiveShadows = true;
            }
            return go;
        }

        /// <summary>
        /// The models Sweep may release: Project Precision's rods and reels (198 rods and the reels, 3-7 MB each: the
        /// shop browses them all, so keeping every one loaded for the session would grow without end). The rest (fish,
        /// buildings, props, people) belong to the fishery and stay.
        /// </summary>
        public static bool Releasable(string id) => id.StartsWith("factory/rod_", StringComparison.Ordinal)
                                                    || id.StartsWith("factory/reel_", StringComparison.Ordinal)
                                                    || id.StartsWith("factory/lure_", StringComparison.Ordinal);

        /// <summary>How many models Sweep has released (the smoke reads it).</summary>
        public static int Released { get; private set; }

        /// <summary>The releasable models loaded now (the smoke reads it).</summary>
        public static int LoadedReleasable
        {
            get
            {
                int n = 0;
                foreach (var kv in Templates)
                    if (kv.Value != null && Releasable(kv.Key))
                        n++;
                return n;
            }
        }

        private static readonly List<string> Unused = new();

        /// <summary>
        /// Releases the factory gear no one uses: not in <paramref name="keep"/> (the tackle in hand, the anglers' gear),
        /// no copy alive, not asked for in the last <paramref name="idleSeconds"/>. Its template, meshes, materials and
        /// pictures go (GltfImport.Dispose); asked for again it loads again.
        /// </summary>
        public static void Sweep(ICollection<string> keep, float idleSeconds = 20f)
        {
            float now = Time.realtimeSinceStartup;
            Unused.Clear();
            foreach (var kv in Templates)
            {
                if (kv.Value == null || !Releasable(kv.Key) || keep.Contains(kv.Key))
                    continue;
                if (Touched.TryGetValue(kv.Key, out float t) && now - t < idleSeconds)
                    continue;
                if (Live.TryGetValue(kv.Key, out var live))
                {
                    live.RemoveAll(g => g == null);
                    if (live.Count > 0)
                        continue;
                }
                Unused.Add(kv.Key);
            }
            foreach (var id in Unused)
                Release(id);
        }

        private static void Release(string id)
        {
            if (Templates.TryGetValue(id, out var template) && template != null)
                Object.Destroy(template);
            Templates.Remove(id);
            BoundsCache.Remove(id);
            Live.Remove(id);
            if (ImportOf.TryGetValue(id, out var gltf))
            {
                Imports.Remove(gltf);
                ImportOf.Remove(id);
                gltf.Dispose();
            }
            Released++;
        }

        /// <summary>The template itself (for reading its animation clips).</summary>
        public static GameObject? Template(string id) => Templates.TryGetValue(id, out var t) ? t : null;

        /// <summary>The model's bounding box in its own space (all its renderers).</summary>
        public static Bounds BoundsOf(string id)
        {
            if (BoundsCache.TryGetValue(id, out var b))
                return b;
            var go = Spawn(id);
            b = new Bounds(Vector3.zero, Vector3.zero);
            if (go != null)
            {
                go.transform.SetParent(null, false);
                go.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                go.transform.localScale = Vector3.one;
                bool first = true;
                foreach (var r in go.GetComponentsInChildren<Renderer>())
                {
                    var rb = r is SkinnedMeshRenderer s ? s.bounds : r.bounds;
                    if (first) { b = rb; first = false; }
                    else b.Encapsulate(rb);
                }
                Object.Destroy(go);
                BoundsCache[id] = b;
            }
            return b;
        }

        /// <summary>The JSON written beside a model (reel frames, a fish's nose, a character's pictures), or null.</summary>
        public static string? Json(string id)
        {
            string path = Path.Combine(Root, id + ".json");
            return File.Exists(path) ? File.ReadAllText(path) : null;
        }

        private static readonly Dictionary<string, Texture2D?> Pictures = new();

        /// <summary>A loose picture from StreamingAssets/Models (png or jpg), or null; <paramref name="linear"/> for data
        /// pictures (normal maps, ambient occlusion), which must not be colour-corrected as sRGB.</summary>
        public static Texture2D? Picture(string pathWithoutExtension, bool linear = false, System.Action<Color32[]>? grade = null)
        {
            string key = (linear ? pathWithoutExtension + "#linear" : pathWithoutExtension) + (grade != null ? "#graded" : "");
            if (Pictures.TryGetValue(key, out var t))
                return t;
            t = null;
            foreach (var ext in new[] { ".png", ".jpg" })
            {
                string path = Path.Combine(Root, pathWithoutExtension + ext);
                if (!File.Exists(path))
                    continue;
                // compressed once and kept in TexCache (Texture2D.Compress ran on the main thread for every person)
                string cacheKey = $"model_{pathWithoutExtension}_{(linear ? "l" : "s")}_{(grade != null ? "g" : "p")}_{TexCache.Stamp(path)}";
                if (TexCache.Read(cacheKey) is { } cached)
                {
                    t = TexCache.Make(cached, pathWithoutExtension, TextureWrapMode.Repeat, 8);
                    break;
                }
                var raw = new Texture2D(2, 2, TextureFormat.RGBA32, false, linear);
                raw.LoadImage(File.ReadAllBytes(path), false);
                var px = raw.GetPixels32();
                int w = raw.width, h = raw.height;
                Object.Destroy(raw);
                grade?.Invoke(px);
                var entry = TexCache.Encode(px, w, h, linear, true);
                TexCache.WriteLater(cacheKey, entry);
                t = TexCache.Make(entry, pathWithoutExtension, TextureWrapMode.Repeat, 8);
                break;
            }
            Pictures[key] = t;
            return t;
        }

        private static readonly HashSet<Material> Matted = new();

        /// <summary>
        /// FishAsset.Foreign in the Godot game: the Meshy fish read matt (metallic about 0.1, roughness 0.5) instead of the
        /// file's own metal/roughness, which made them look like wet plastic or chrome.
        /// </summary>
        private static void FishLook(GameObject model)
        {
            foreach (var r in model.GetComponentsInChildren<Renderer>(true))
                foreach (var m in r.sharedMaterials)
                {
                    if (m == null || !Matted.Add(m))
                        continue;
                    foreach (var name in new[] { "metallicFactor", "_Metallic" })
                        if (m.HasProperty(name))
                            m.SetFloat(name, 0.1f);
                    foreach (var name in new[] { "roughnessFactor", "_Roughness" })
                        if (m.HasProperty(name))
                            m.SetFloat(name, 0.5f);
                    if (m.HasProperty("_Glossiness"))
                        m.SetFloat("_Glossiness", 0.5f);
                    foreach (var name in new[] { "metallicRoughnessTexture", "_MetallicGlossMap" })
                        if (m.HasProperty(name))
                            m.SetTexture(name, null);
                }
        }

        // the pictures' slots in glTFast's and the game's materials
        private static readonly string[] PictureSlots = { "_BaseColorMap", "_MainTex", "_BaseMap", "_NormalMap", "_BumpMap", "_MaskMap", "_MetallicGlossMap", "_OcclusionMap", "_EmissiveColorMap", "baseColorTexture", "normalTexture", "metallicRoughnessTexture", "occlusionTexture", "emissiveTexture" };

        /// <summary>
        /// The models whose pictures are block compressed as they load: all but the factory's (their shared library is
        /// handled by <see cref="ShareTextures"/>). glTFast uploads JPEG/PNG as plain RGBA32/RGB24 (RGB24 is padded to
        /// four bytes on the GPU): the buildings', props', fish, trees' and the NPC anglers' 2-4K pictures filled some
        /// 8.9 GB of the 10 GB card on High (0.22.3: VRAM full, the GPU paging over PCIe), BC1/BC3 hold them in a
        /// quarter to a sixth.
        /// </summary>
        private static bool Compresses(string id) => !id.StartsWith("factory/", StringComparison.Ordinal) && !NoCompression;

        /// <summary>FISHSIM_MODEL_TEXTURES=raw keeps the models' pictures as glTFast makes them (a before/after check).</summary>
        private static readonly bool NoCompression = Environment.GetEnvironmentVariable("FISHSIM_MODEL_TEXTURES") == "raw";

        /// <summary>
        /// The factory anglers' pictures block compressed (glTFast uploads PNG/JPEG as plain RGBA: the 4K skin atlas
        /// alone took 3 x 85 MB with its mips per body; compressed 11 MB colour, 22 MB normal map, 22 MB occlusion,
        /// roughness and thickness): colour BC1 (BC3 with an alpha: hair, lashes, the skin's thickness in the
        /// metal-roughness picture's alpha), normal maps BC3 as DXT5nm (x in alpha, y in green: FSUnpackNormal reads
        /// both). Encoded on worker threads by <see cref="TexCache"/> and kept in its cache (keyed by the glb's size), so
        /// later starts only read them back; the readable originals are freed.
        /// </summary>
        private static async Task CompressPictures(string id, GameObject template)
        {
            try
            {
                double start = LoadLog.Now;
                long stamp = TexCache.Stamp(FileOf(id));
                var mats = new List<Material>();
                foreach (var r in template.GetComponentsInChildren<Renderer>(true))
                    foreach (var m in r.sharedMaterials)
                        if (m != null && !mats.Contains(m))
                            mats.Add(m);
                var normals = new HashSet<Texture2D>();
                foreach (var m in mats)
                    foreach (var slot in PictureSlots)
                        if (m.HasProperty(slot) && m.GetTexture(slot) is Texture2D t
                            && (slot.Contains("Normal") || slot.Contains("normal") || slot.Contains("Bump")))
                            normals.Add(t);
                var done = new Dictionary<Texture2D, Texture2D>();
                long before = 0, after = 0;
                foreach (var m in mats)
                    foreach (var slot in PictureSlots)
                    {
                        if (!m.HasProperty(slot) || m.GetTexture(slot) is not Texture2D t)
                            continue;
                        if (!done.TryGetValue(t, out var c))
                        {
                            before += UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong(t);
                            c = await Compressed(id, done.Count, stamp, t, normals.Contains(t));
                            after += UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong(c);
                            done[t] = c;
                        }
                        if (c != t)
                            m.SetTexture(slot, c);
                    }
                int n = 0;
                foreach (var kv in done)
                    if (kv.Value != kv.Key)
                    {
                        Object.Destroy(kv.Key);
                        n++;
                    }
                    else if (kv.Key != null && kv.Key.isReadable)
                        kv.Key.Apply(false, true);   // left as it is (a size not a multiple of 4): only its CPU copy freed
                Debug.Log($"MODELS {id}: {n} of {done.Count} pictures block compressed, {before / 1048576} -> {after / 1048576} MB, {(LoadLog.Now - start) / 1000.0:0.0} s");
            }
            catch (Exception e)
            {
                Debug.LogWarning($"Model {id}: pictures left uncompressed ({e.Message})");
            }
        }

        private static async Task<Texture2D> Compressed(string id, int index, long stamp, Texture2D t, bool normal)
        {
            if (!t.isReadable || t.width % 4 != 0 || t.height % 4 != 0
                || t.format is not (TextureFormat.RGBA32 or TextureFormat.RGB24 or TextureFormat.ARGB32))
                return t;
            bool linear = !UnityEngine.Experimental.Rendering.GraphicsFormatUtility.IsSRGBFormat(t.graphicsFormat);
            string key = $"model_{id}_{index}_{t.name}_{t.width}x{t.height}_{stamp}_{(normal ? "nm" : "c")}";
            var e = await Task.Run(() => TexCache.Read(key));
            if (e == null)
            {
                var px = t.GetPixels32(0);
                int w = t.width, h = t.height;
                bool alpha = normal;
                if (normal)
                    for (int i = 0; i < px.Length; i++)
                        px[i] = new Color32(255, px[i].g, 0, px[i].r);
                else
                    for (int i = 0; i < px.Length && !alpha; i++)
                        alpha = px[i].a < 250;
                var top = px;
                e = await Task.Run(() => TexCache.Encode(top, w, h, linear, alpha));
                TexCache.WriteLater(key, e);
            }
            return TexCache.Make(e, t.name, t.wrapMode, t.anisoLevel);
        }

        /// <summary>The photographed cloth's threads per garment material: (detail map, tiles per metre of TEXCOORD_1).</summary>
        private static readonly Dictionary<Material, (Texture2D Map, float TilesPerMetre)> DetailMaps = new();

        /// <summary>
        /// The detail map a factory garment carries for this material (glb material extras "detail_map": one tile of a
        /// CC0 photographed cloth, Unity HDRP detail packing, linear; tile_m metres a tile on TEXCOORD_1, which the game
        /// import turns into metres), or null. glTFast does not read material extras, and the picture is used by no
        /// material slot: ReadDetailMaps decodes it itself, linear.
        /// </summary>
        public static (Texture2D Map, float TilesPerMetre)? DetailMapOf(Material m)
            => m != null && DetailMaps.TryGetValue(m, out var d) ? d : null;

        private static void ReadDetailMaps(string id, byte[] glb, GameObject template)
        {
            try
            {
                if (glb.Length < 20 || BitConverter.ToUInt32(glb, 0) != 0x46546C67)
                    return;
                int jsonLen = BitConverter.ToInt32(glb, 12);
                string text = System.Text.Encoding.UTF8.GetString(glb, 20, jsonLen);
                if (!text.Contains("detail_map"))
                    return;
                var root = Newtonsoft.Json.Linq.JObject.Parse(text);
                if (root["materials"] is not Newtonsoft.Json.Linq.JArray materials)
                    return;
                int binStart = 20 + jsonLen + 8;
                var byName = new Dictionary<string, (Texture2D, float)>();
                foreach (var mat in materials)
                {
                    var dm = mat["extras"]?["detail_map"];
                    if (dm == null || dm["texture"] == null || dm["tile_m"] == null)
                        continue;
                    float tile = (float)dm["tile_m"]!;
                    var img = root["images"]?[(int)root["textures"]![(int)dm["texture"]!]!["source"]!];
                    var view = img?["bufferView"] != null ? root["bufferViews"]?[(int)img["bufferView"]!] : null;
                    if (view == null || tile <= 0f)
                        continue;
                    int off = (int?)view["byteOffset"] ?? 0;
                    int len = (int)view["byteLength"]!;
                    var data = new byte[len];
                    Buffer.BlockCopy(glb, binStart + off, data, 0, len);
                    var t = new Texture2D(2, 2, TextureFormat.RGBA32, true, true) { name = $"{mat["name"]}_detail", wrapMode = TextureWrapMode.Repeat, anisoLevel = 8 };
                    if (!t.LoadImage(data, true))
                    {
                        Object.Destroy(t);
                        continue;
                    }
                    byName[(string?)mat["name"] ?? ""] = (t, 1f / tile);
                }
                foreach (var r in template.GetComponentsInChildren<Renderer>(true))
                    foreach (var m in r.sharedMaterials)
                        if (m != null && byName.TryGetValue(m.name.Replace(" (Instance)", "").Trim(), out var d))
                            DetailMaps[m] = d;
                Debug.Log($"MODELS {id}: {byName.Count} cloth detail maps");
            }
            catch (Exception e)
            {
                Debug.LogWarning($"Model {id}: detail maps not read ({e.Message})");
            }
        }

        /// <summary>A transform anywhere under <paramref name="root"/> with this name.</summary>
        public static Transform? Find(Transform root, string name)
        {
            if (root.name == name)
                return root;
            foreach (Transform c in root)
                if (Find(c, name) is { } t)
                    return t;
            return null;
        }

        /// <summary>
        /// A fish model laid along +Z (nose forward) and +Y up, one metre long and centred, under a new holder; null
        /// without a loaded model for the species (FishMesh is then used).
        /// </summary>
        public static GameObject? Fish(string speciesId)
        {
            var model = Spawn("fish/" + speciesId);
            if (model == null)
                return null;
            var holder = new GameObject("Fish " + speciesId);
            var b = BoundsOf("fish/" + speciesId);
            float length = Mathf.Max(b.size.z, 0.01f);
            model.transform.SetParent(holder.transform, false);
            model.transform.localScale = Vector3.one / length;
            model.transform.localPosition = -b.center / length;
            FishSwim.Dress(holder);
            return holder;
        }
    }
}

using System;
using System.IO;
using System.Linq;
using System.Reflection;
using FishingSim.Benchmark;
using FishingSim.Game;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.EditorTools
{
    /// <summary>
    /// The HDRP prototype (docs/GraphicsOverhaul/ROADMAP.md, stage 1): sets HDRP up (pipeline asset with water,
    /// volumetric clouds, SSR, SSGI; global settings), makes the scene Photorealistic_Lake_Benchmark (sun, camera,
    /// global volume, HDRP Water, a Unity Terrain of the game's map with Poly Haven layers blended by height) and builds
    /// it: -executeMethod FishingSim.EditorTools.HdrpBenchmark.Build -customBuildPath OUT.exe
    /// </summary>
    public static class HdrpBenchmark
    {
        private const string ScenePath = "Assets/Scenes/Photorealistic_Lake_Benchmark.unity";
        private const string Folder = "Assets/Benchmark";

        private static string Arg(string name, string fallback)
        {
            var args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, name);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : fallback;
        }

        public static void Build()
        {
            Setup();
            string path = Arg("-customBuildPath", "../build/hdrp/Windows/Benchmark.exe");
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                target = BuildTarget.StandaloneWindows64,
                targetGroup = BuildTargetGroup.Standalone,
                locationPathName = path,
            });
            Debug.Log($"Build {report.summary.result}: {report.summary.totalSize / 1048576} MB -> {path}");
            if (report.summary.result != BuildResult.Succeeded)
            {
                foreach (var step in report.steps)
                    foreach (var m in step.messages.Where(m => m.type == LogType.Error || m.type == LogType.Exception))
                        Debug.LogError(m.content);
                EditorApplication.Exit(1);
            }
        }

        public static void Setup()
        {
            Directory.CreateDirectory(Folder);
            Directory.CreateDirectory("Assets/Scenes");
            PlayerSettings.productName = "FishfoldBenchmark";
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.runInBackground = true;
            PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
            PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.StandaloneWindows64, false);
            PlayerSettings.SetGraphicsAPIs(BuildTarget.StandaloneWindows64, new[] { GraphicsDeviceType.Direct3D12 });

            var asset = Pipeline();
            var profile = Profile();
            IncludeGltfShaders();

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.lightUnit = LightUnit.Lux;
            sun.intensity = 120000f;
            sun.shadows = LightShadows.Soft;
            sun.gameObject.AddComponent<HDAdditionalLightData>();
            sun.transform.rotation = Quaternion.Euler(50f, 10f, 0f);

            var cam = new GameObject("Camera").AddComponent<Camera>();
            cam.tag = "MainCamera";
            cam.nearClipPlane = 0.03f;
            cam.farClipPlane = 20000f;
            cam.fieldOfView = 60f;
            var hdCam = cam.gameObject.AddComponent<HDAdditionalCameraData>();
            hdCam.antialiasing = HDAdditionalCameraData.AntialiasingMode.TemporalAntialiasing;

            var volume = new GameObject("Sky and Fog Volume").AddComponent<Volume>();
            volume.isGlobal = true;
            volume.sharedProfile = profile;

            var water = new GameObject("Lake Water").AddComponent<WaterSurface>();
            water.surfaceType = WaterSurfaceType.OceanSeaLake;
            water.geometryType = WaterGeometryType.Infinite;
            water.transform.position = Vector3.zero;

            var lake = BenchmarkSite.MakeLake();
            MakeTerrain(lake);

            var bench = new GameObject("Benchmark").AddComponent<LakeBenchmark>();
            bench.Sun = sun;
            bench.Cam = cam;
            bench.Volume = volume;
            bench.Water = water;
            (bench.LeafTemplate, bench.BarkTemplate) = Templates();

            EditorSceneManager.SaveScene(scene, ScenePath);
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
            AssetDatabase.SaveAssets();
            Debug.Log($"BENCH setup done: pipeline {GraphicsSettings.defaultRenderPipeline?.name}");
        }

        /// <summary>The HDRP asset (water, volumetric clouds, SSR, SSGI, contact shadows on) as the project's pipeline,
        /// and HDRP's global settings.</summary>
        private static HDRenderPipelineAsset Pipeline()
        {
            const string path = Folder + "/HDRP.asset";
            var asset = AssetDatabase.LoadAssetAtPath<HDRenderPipelineAsset>(path);
            if (asset == null)
            {
                asset = ScriptableObject.CreateInstance<HDRenderPipelineAsset>();
                AssetDatabase.CreateAsset(asset, path);
            }
            var s = asset.currentPlatformRenderPipelineSettings;
            s.supportWater = true;
            s.supportWaterDecals = true;
            s.supportVolumetricClouds = true;
            s.supportVolumetrics = true;
            s.supportSSR = true;
            s.supportSSGI = true;
            s.supportSSAO = true;
            s.supportMotionVectors = true;
            asset.currentPlatformRenderPipelineSettings = s;
            EditorUtility.SetDirty(asset);
            GraphicsSettings.defaultRenderPipeline = asset;
            for (int i = 0; i < QualitySettings.names.Length; i++)
            {
                QualitySettings.SetQualityLevel(i, false);
                QualitySettings.renderPipeline = null;   // every level uses the default
            }
            var ensure = typeof(HDRenderPipelineAsset).Assembly.GetType("UnityEngine.Rendering.HighDefinition.HDRenderPipelineGlobalSettings")
                ?.GetMethod("Ensure", BindingFlags.NonPublic | BindingFlags.Static);
            var global = ensure?.Invoke(null, new object[] { true });
            Debug.Log($"BENCH HDRP asset {path}, global settings {(global as UnityEngine.Object)?.name ?? "none"}");
            return asset;
        }

        /// <summary>The look: physically based sky, volumetric clouds and fog, automatic exposure (histogram, instant),
        /// ACES, SSR, SSGI, SSAO, contact shadows, HDRP Water on.</summary>
        private static VolumeProfile Profile()
        {
            const string path = Folder + "/LakeVolume.asset";
            AssetDatabase.DeleteAsset(path);
            var p = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(p, path);
            var env = p.Add<VisualEnvironment>(true);
            env.skyType.value = (int)SkyType.PhysicallyBased;
            var sky = p.Add<PhysicallyBasedSky>(true);
            sky.aerosolDensity.value = 0.05f;       // a Central European summer haze (the default is a desert-clear 0.012)
            var foliage = Foliage();
            if (foliage != null)
            {
                var list = p.Add<DiffusionProfileList>(true);
                list.diffusionProfiles.value = new[] { foliage };
            }
            var clouds = p.Add<VolumetricClouds>(true);
            clouds.enable.value = true;
            var fog = p.Add<Fog>(true);
            fog.enabled.value = true;
            fog.enableVolumetricFog.value = true;
            fog.meanFreePath.value = 3000f;
            fog.baseHeight.value = 0f;
            fog.maximumHeight.value = 60f;
            var exposure = p.Add<Exposure>(true);
            exposure.mode.value = ExposureMode.AutomaticHistogram;
            exposure.adaptationMode.value = AdaptationMode.Fixed;
            exposure.limitMin.value = -4f;
            exposure.limitMax.value = 16f;
            var tone = p.Add<Tonemapping>(true);
            tone.mode.value = TonemappingMode.ACES;
            var ssr = p.Add<ScreenSpaceReflection>(true);
            ssr.enabled.value = true;
            var gi = p.Add<GlobalIllumination>(true);
            gi.enable.value = true;
            var ao = p.Add<ScreenSpaceAmbientOcclusion>(true);
            ao.intensity.value = 0.6f;
            var contact = p.Add<ContactShadows>(true);
            contact.enable.value = true;
            var water = p.Add<WaterRendering>(true);
            water.enable.value = true;
            foreach (var c in p.components)
                AssetDatabase.AddObjectToAsset(c, p);
            EditorUtility.SetDirty(p);
            AssetDatabase.SaveAssets();
            return p;
        }

        private static DiffusionProfileSettings? Foliage() => AssetDatabase.LoadAssetAtPath<DiffusionProfileSettings>(
            "Packages/com.unity.render-pipelines.high-definition/Runtime/RenderPipelineResources/FoliageDiffusionProfile.asset");

        /// <summary>HDRP/Lit templates the run copies for the plants: leaf cards (alpha clipped, two-sided with mirrored
        /// normals, translucent through HDRP's foliage diffusion profile) and wood (a normal map slot, so the variant with
        /// _NORMALMAP is built). Made here so their shader variants go into the build.</summary>
        private static (Material Leaf, Material Bark) Templates()
        {
            const string flatPath = Folder + "/FlatNormal.png";
            var flat = new Texture2D(4, 4, TextureFormat.RGBA32, false, true);
            var px = new Color32[16];
            for (int i = 0; i < px.Length; i++) px[i] = new Color32(128, 128, 255, 255);
            flat.SetPixels32(px);
            File.WriteAllBytes(flatPath, flat.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(flat);
            AssetDatabase.Refresh();
            Import(flatPath, TextureImporterType.NormalMap, false);
            var flatTex = AssetDatabase.LoadAssetAtPath<Texture2D>(flatPath);

            var lit = Shader.Find("HDRP/Lit");
            var leaf = new Material(lit) { name = "Leaf", enableInstancing = true };
            leaf.SetFloat("_DoubleSidedEnable", 1f);
            leaf.SetFloat("_DoubleSidedNormalMode", 1f);   // mirror: both faces lit like the front
            leaf.SetFloat("_Smoothness", 0.38f);
            leaf.SetFloat("_Thickness", 0.25f);
            HDMaterial.SetAlphaClipping(leaf, true);
            HDMaterial.SetAlphaCutoff(leaf, 0.45f);
            Save(leaf, Folder + "/Leaf.mat");          // an asset first: the diffusion profile is kept as a sub-asset
            if (Foliage() is { } foliage)
            {
                leaf.SetMaterialType(MaterialId.LitTranslucent);
                HDMaterial.SetDiffusionProfile(leaf, foliage);
            }
            HDMaterial.ValidateMaterial(leaf);
            EditorUtility.SetDirty(leaf);
            AssetDatabase.SaveAssets();

            var bark = new Material(lit) { name = "Bark", enableInstancing = true };
            bark.SetTexture("_NormalMap", flatTex);
            bark.SetFloat("_Smoothness", 0.25f);
            HDMaterial.ValidateMaterial(bark);
            Save(bark, Folder + "/Bark.mat");
            return (AssetDatabase.LoadAssetAtPath<Material>(Folder + "/Leaf.mat"), AssetDatabase.LoadAssetAtPath<Material>(Folder + "/Bark.mat"));
        }

        private static void Save(Material m, string path)
        {
            AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(m, path);
        }

        /// <summary>glTFast's HDRP shader graphs and variant collections stay in the build (the models load at run time).</summary>
        private static void IncludeGltfShaders()
        {
            var gs = AssetDatabase.LoadAssetAtPath<GraphicsSettings>("ProjectSettings/GraphicsSettings.asset");
            var so = new SerializedObject(gs);
            var always = so.FindProperty("m_AlwaysIncludedShaders");
            // the game's built-in shaders are of no use here
            always.ClearArray();
            foreach (var name in new[] { "Shader Graphs/glTF-pbrMetallicRoughness", "Shader Graphs/glTF-unlit",
                         "Shader Graphs/glTF-pbrSpecularGlossiness", "HDRP/TerrainLit", "HDRP/Lit" })
            {
                var shader = Shader.Find(name);
                if (shader == null)
                {
                    Debug.LogWarning("BENCH shader missing: " + name);
                    continue;
                }
                always.arraySize++;
                always.GetArrayElementAtIndex(always.arraySize - 1).objectReferenceValue = shader;
            }
            var preloaded = so.FindProperty("m_PreloadedShaders");
            preloaded.ClearArray();
            so.ApplyModifiedPropertiesWithoutUndo();
        }

        private static readonly (string Id, float Smooth)[] Layers =
        {
            ("leafy_grass", 0.12f), ("forest_leaves_02", 0.1f), ("coast_sand_03", 0.16f), ("dry_river_pebbles", 0.22f), ("rock_face_04", 0.2f),
        };

        /// <summary>The game's map as a Unity Terrain (heights from Lake.HeightAt over the play area and 160 m round it),
        /// four Poly Haven layers painted from Lake.GroundAt: meadow, forest floor, beach sand, the lake bed.</summary>
        private static void MakeTerrain(Lake lake)
        {
            var (x0, z0, x1, z1) = BenchmarkSite.Bounds(lake);
            float size = Mathf.Max(x1 - x0, z1 - z0);
            const int res = 1025, splat = 1024;
            var hs = new float[res, res];
            float lo = float.MaxValue, hi = float.MinValue;
            var raw = new float[res, res];
            for (int j = 0; j < res; j++)
                for (int i = 0; i < res; i++)
                {
                    float h = lake.HeightAt(x0 + size * i / (res - 1), z0 + size * j / (res - 1));
                    raw[j, i] = h;
                    lo = Mathf.Min(lo, h);
                    hi = Mathf.Max(hi, h);
                }
            for (int j = 0; j < res; j++)
                for (int i = 0; i < res; i++)
                    hs[j, i] = (raw[j, i] - lo) / (hi - lo);
            var td = new TerrainData { heightmapResolution = res, alphamapResolution = splat, baseMapResolution = 1024 };
            td.size = new Vector3(size, hi - lo, size);
            // the asset first: alphamaps set before CreateAsset stayed out of the file and the build drew
            // only the first layer everywhere
            const string tdPath = Folder + "/LakeTerrain.asset";
            AssetDatabase.DeleteAsset(tdPath);
            AssetDatabase.CreateAsset(td, tdPath);
            td.SetHeights(0, 0, hs);

            var loc = lake.Location;
            float rockLine = loc.RockLine;
            // the photographed layers take the map's brightness and part of its hue (LakeBed.ApplyGroundTints)
            Color G(Compat.Color c) => new(c.R, c.G, c.B);
            var targets = new (Color Target, float Share)[]
            {
                (Color.Lerp(G(loc.GrassColor), Color.gray * 0.4f, 0.15f), 0.45f),
                (Color.Lerp(G(loc.DarkGrassColor), G(loc.PathColor), 0.6f) * 0.75f, 0.15f),
                (G(loc.SandColor), 0.3f),
                (G(loc.SandColor) * 0.7f, 0.3f),
                (Color.clear, 0f),
            };
            var layers = Layers.Select((l, k) => Layer(l.Id, l.Smooth, targets[k].Target, targets[k].Share)).ToArray();
            td.terrainLayers = layers;
            var alpha = new float[splat, splat, layers.Length];
            for (int j = 0; j < splat; j++)
                for (int i = 0; i < splat; i++)
                {
                    float x = x0 + size * (i + 0.5f) / splat, z = z0 + size * (j + 0.5f) / splat;
                    float h = lake.HeightAt(x, z);
                    var g = lake.GroundAt(x, z, h);
                    float forest = Mathf.Max(g.Forest, g.Path * 0.6f);
                    float sand = g.Sand + g.Path * 0.4f;
                    float bed = Mathf.Max(g.Bed, h < -0.15f ? 1f : 0f);
                    if (h < 0f)
                    {
                        // under water only the bed and its sand/gravel (the shallows showed the meadow's leaf litter)
                        forest = 0f;
                        sand = Mathf.Clamp01(g.Sand);
                        bed = 1f - sand;
                    }
                    float grass = Mathf.Max(0f, 1f - forest - sand - bed);
                    // a wet strip of sand/gravel along the waterline: a 1.5 m alphamap texel there spans the
                    // water's edge and blended the meadow under the water
                    float wet = 1f - Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.05f, 0.35f, h));
                    sand += grass * wet;
                    grass *= 1f - wet;
                    float sum = grass + forest + sand + bed + 1e-5f;
                    // rock on steep slopes and over the map's rock line, broken up by noise (terrain.gdshader's rule)
                    float steep = td.GetSteepness((i + 0.5f) / splat, (j + 0.5f) / splat);
                    float n = Mathf.PerlinNoise(x * 0.031f, z * 0.031f);
                    float rock = Mathf.Max(Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(24f, 36f, steep + (n - 0.5f) * 8f)),
                        Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(rockLine, rockLine + 8f, h + (n - 0.5f) * 10f)) * Mathf.InverseLerp(0.35f, 0.65f, n));
                    if (h < 0.3f) rock = 0f;
                    float keep = (1f - rock) / sum;
                    alpha[j, i, 0] = grass * keep;
                    alpha[j, i, 1] = forest * keep;
                    alpha[j, i, 2] = sand * keep;
                    alpha[j, i, 3] = bed * keep;
                    alpha[j, i, 4] = rock;
                }
            td.SetAlphamaps(0, 0, alpha);
            foreach (var t in td.alphamapTextures)
                if (!AssetDatabase.Contains(t))
                    AssetDatabase.AddObjectToAsset(t, td);
            EditorUtility.SetDirty(td);
            AssetDatabase.SaveAssets();
            Debug.Log($"BENCH terrain alphamaps {td.alphamapTextureCount}, in asset {td.alphamapTextures.All(AssetDatabase.Contains)}");

            var mat = new Material(Shader.Find("HDRP/TerrainLit"));
            // no height blend: with it a layer of weight 0 but tall relief (leafy_grass) won through the lake bed
            mat.SetFloat("_EnableHeightBlend", 0f);
            // what TerrainLitGUI would switch on: five layers, normal and mask maps
            mat.EnableKeyword("_TERRAIN_8_LAYERS");
            mat.EnableKeyword("_NORMALMAP");
            mat.EnableKeyword("_MASKMAP");
            AssetDatabase.CreateAsset(mat, Folder + "/LakeTerrain.mat");

            var go = Terrain.CreateTerrainGameObject(td);
            go.name = "Lake Terrain";
            go.transform.position = new Vector3(x0, lo, z0);
            var terrain = go.GetComponent<Terrain>();
            terrain.materialTemplate = mat;
            terrain.drawInstanced = true;
            terrain.heightmapPixelError = 3f;
            terrain.basemapDistance = 400f;
            Debug.Log($"BENCH terrain {size:0} m, heights {lo:0.0}..{hi:0.0} m, {res}^2");
        }

        /// <summary>A terrain layer from a Poly Haven set in StreamingAssets/Textures (colour, OpenGL normal, height in
        /// the mask map's blue channel for the height blend), tiled at the set's real size.</summary>
        private static TerrainLayer Layer(string id, float smoothness, Color target, float share)
        {
            string src = Path.Combine(Application.streamingAssetsPath, "Textures", id);
            string dst = $"{Folder}/Textures/{id}";
            Directory.CreateDirectory(dst);
            File.Copy(Path.Combine(src, "diff.jpg"), $"{dst}/diff.jpg", true);
            File.Copy(Path.Combine(src, "nor.jpg"), $"{dst}/nor.jpg", true);
            // mask map: R metallic 0, G occlusion 1, B height (the set's displacement), A smoothness
            var disp = new Texture2D(2, 2);
            disp.LoadImage(File.ReadAllBytes(Path.Combine(src, File.Exists(Path.Combine(src, "disp.jpg")) ? "disp.jpg" : "diff.jpg")));
            int w = Mathf.Min(disp.width, 2048), hgt = Mathf.Min(disp.height, 2048);
            var rt = RenderTexture.GetTemporary(w, hgt, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
            Graphics.Blit(disp, rt);
            var small = new Texture2D(w, hgt, TextureFormat.RGBA32, false, true);
            RenderTexture.active = rt;
            small.ReadPixels(new Rect(0, 0, w, hgt), 0, 0);
            RenderTexture.active = null;
            RenderTexture.ReleaseTemporary(rt);
            var px = small.GetPixels32();
            byte a = (byte)(smoothness * 255f);
            for (int i = 0; i < px.Length; i++)
                px[i] = new Color32(0, 255, px[i].r, a);
            small.SetPixels32(px);
            File.WriteAllBytes($"{dst}/mask.png", small.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(small);
            UnityEngine.Object.DestroyImmediate(disp);
            // the set's mean colour (gamma) -> the tint that brings it to the map's colour
            var tint = Vector4.one;
            if (target.maxColorComponent > 0f)
            {
                var diff = new Texture2D(2, 2);
                diff.LoadImage(File.ReadAllBytes(Path.Combine(src, "diff.jpg")));
                var rt2 = RenderTexture.GetTemporary(64, 64, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                Graphics.Blit(diff, rt2);
                var tiny = new Texture2D(64, 64, TextureFormat.RGBA32, false, false);
                RenderTexture.active = rt2;
                tiny.ReadPixels(new Rect(0, 0, 64, 64), 0, 0);
                RenderTexture.active = null;
                RenderTexture.ReleaseTemporary(rt2);
                var mean = Color.black;
                foreach (var c in tiny.GetPixels()) mean += c;
                mean /= 64f * 64f;
                UnityEngine.Object.DestroyImmediate(tiny);
                UnityEngine.Object.DestroyImmediate(diff);
                static float Lum(Color c) => c.r * 0.299f + c.g * 0.587f + c.b * 0.114f;
                float lm = Mathf.Max(Lum(mean), 1e-3f), lt = Mathf.Max(Lum(target), 1e-3f);
                for (int c = 0; c < 3; c++)
                {
                    float hue = Mathf.Lerp(1f, (target[c] / lt) / Mathf.Max(mean[c] / lm, 1e-3f), share);
                    tint[c] = Mathf.Pow(lt / lm * hue, 2.2f);   // a gamma-space factor on a linear-space picture
                }
                Debug.Log($"BENCH layer {id}: mean {mean}, target {target}, tint {tint}");
            }
            AssetDatabase.Refresh();
            Import($"{dst}/diff.jpg", TextureImporterType.Default, true);
            Import($"{dst}/nor.jpg", TextureImporterType.NormalMap, false);
            Import($"{dst}/mask.png", TextureImporterType.Default, false);

            float metres = 2f;
            var info = Path.Combine(src, "info.json");
            if (File.Exists(info))
            {
                var m = System.Text.RegularExpressions.Regex.Match(File.ReadAllText(info), "\"metres\"\\s*:\\s*\\[\\s*([0-9.]+)");
                if (m.Success)
                    metres = float.Parse(m.Groups[1].Value, System.Globalization.CultureInfo.InvariantCulture);
            }
            var layer = new TerrainLayer
            {
                diffuseTexture = AssetDatabase.LoadAssetAtPath<Texture2D>($"{dst}/diff.jpg"),
                normalMapTexture = AssetDatabase.LoadAssetAtPath<Texture2D>($"{dst}/nor.jpg"),
                maskMapTexture = AssetDatabase.LoadAssetAtPath<Texture2D>($"{dst}/mask.png"),
                tileSize = new Vector2(metres, metres),
                normalScale = 1f,
                smoothness = smoothness,
                diffuseRemapMin = Vector4.zero,
                diffuseRemapMax = tint,
            };
            string path = $"{Folder}/{id}.terrainlayer";
            AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(layer, path);
            return layer;
        }

        private static void Import(string path, TextureImporterType type, bool srgb)
        {
            var imp = (TextureImporter)AssetImporter.GetAtPath(path);
            imp.textureType = type;
            imp.sRGBTexture = srgb;
            imp.maxTextureSize = 2048;
            imp.mipmapEnabled = true;
            imp.anisoLevel = 8;
            imp.textureCompression = TextureImporterCompression.CompressedHQ;
            imp.SaveAndReimport();
        }
    }
}

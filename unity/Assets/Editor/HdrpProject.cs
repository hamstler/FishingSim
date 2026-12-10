using System;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.Rendering;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.EditorTools
{
    /// <summary>
    /// The game on HDRP (docs/GraphicsOverhaul, stage 2): the pipeline asset and its global settings (made by the build,
    /// like the bootstrap scene), and a check of the game's Shader Graphs (Resources/Shaders/HD, written by
    /// tools/hdrp/shadergraphs.py): -executeMethod FishingSim.EditorTools.HdrpProject.CheckShaders
    /// </summary>
    public static class HdrpProject
    {
        public const string Folder = "Assets/Settings";

        /// <summary>The HDRP asset (water, volumetric clouds and fog, SSR, SSGI, SSAO, motion vectors) as the project's
        /// pipeline on every quality level, and HDRP's global settings.</summary>
        public static HDRenderPipelineAsset Pipeline(string folder = Folder)
        {
            Directory.CreateDirectory(folder);
            string path = folder + "/HDRP.asset";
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
            s.supportSSRTransparent = true;   // the water
            s.supportLightLayers = true;      // studio lights and the arms' fill (HdLook.LightOnly)
            s.supportSSGI = true;
            s.supportSSAO = true;
            s.supportMotionVectors = true;
            s.supportTransparentBackface = true;
            s.supportTransparentDepthPrepass = true;
            QualityTables(ref s);
            // the GPU's and the CPU threads' frame times for the smoke's preset table and HDRP's own scaling
            // (FrameTimingManager; costs next to nothing)
            PlayerSettings.enableFrameTimingStats = true;
            asset.currentPlatformRenderPipelineSettings = s;
            EditorUtility.SetDirty(asset);
            GraphicsSettings.defaultRenderPipeline = asset;
            int was = QualitySettings.GetQualityLevel();
            for (int i = 0; i < QualitySettings.names.Length; i++)
            {
                QualitySettings.SetQualityLevel(i, false);
                QualitySettings.renderPipeline = null;   // every level uses the default
            }
            QualitySettings.SetQualityLevel(was, false);
            var ensure = typeof(HDRenderPipelineAsset).Assembly.GetType("UnityEngine.Rendering.HighDefinition.HDRenderPipelineGlobalSettings")
                ?.GetMethod("Ensure", BindingFlags.NonPublic | BindingFlags.Static);
            var global = ensure?.Invoke(null, new object[] { true });
            Debug.Log($"HDRP asset {path}, global settings {(global as UnityEngine.Object)?.name ?? "none"}");
            AssetDatabase.SaveAssets();
            return asset;
        }

        /// <summary>
        /// The asset's side of the graphics presets (docs/GraphicsOverhaul, stage 7; Game/Settings and HdLook.ApplySettings
        /// pick from these at run time):
        /// - dynamic resolution on, software or hardware (DX11 falls back to software), 50-100 %, the percentage from the
        ///   game's scaler (Settings.RenderPercent, HdLook.Ensure); the upscalers by priority DLSS (the editor's NVIDIA
        ///   module, RTX cards), FSR 2 (the AMD module), else TAA Upscale; the mip bias follows the render size; DLSS and
        ///   FSR 2 without their "optimal settings" so the option's percentage holds;
        /// - the sun's shadow map up to 4096 (Settings.ShadowResolution sets it on the light), 32-bit depth, PCF filtering;
        /// - the fog, SSAO, SSR, SSGI and contact shadows' low / medium / high tables kept at HDRP's defaults (the
        ///   maximum preset uses each component's own values).
        /// </summary>
        private static void QualityTables(ref RenderPipelineSettings s)
        {
            var drs = s.dynamicResolutionSettings;
            drs.enabled = true;
            drs.dynResType = DynamicResolutionType.Hardware;
            drs.minPercentage = 33f;
            drs.maxPercentage = 100f;
            drs.forceResolution = false;
            drs.useMipBias = true;
            drs.upsampleFilter = DynamicResUpscaleFilter.TAAU;
            drs.advancedUpscalerNames = new System.Collections.Generic.List<string> { "DLSS", "FSR2" };
            drs.DLSSUseOptimalSettings = false;
            drs.DLSSPerfQualitySetting = 2;   // quality (the camera picks by the percentage)
            drs.DLSSInjectionPoint = DynamicResolutionHandler.UpsamplerScheduleType.BeforePost;
            drs.FSR2UseOptimalSettings = false;
            drs.FSR2EnableSharpness = true;
            drs.FSR2Sharpness = 0.5f;
            drs.FSR2InjectionPoint = DynamicResolutionHandler.UpsamplerScheduleType.BeforePost;
            drs.TAAUInjectionPoint = DynamicResolutionHandler.UpsamplerScheduleType.BeforePost;
            drs.lowResTransparencyMinimumThreshold = 0f;
            drs.lowResVolumetricCloudsMinimumThreshold = 50f;
            s.dynamicResolutionSettings = drs;

            var shadows = s.hdShadowInitParams;
            shadows.maxDirectionalShadowMapResolution = 4096;
            shadows.shadowResolutionDirectional = new IntScalableSetting(new[] { 1024, 2048, 2048, 4096 }, ScalableSettingSchemaId.With4Levels);
            shadows.directionalShadowFilteringQuality = HDShadowFilteringQuality.Medium;
            shadows.punctualShadowFilteringQuality = HDShadowFilteringQuality.Medium;
            s.hdShadowInitParams = shadows;
        }

        /// <summary>
        /// Materials kept in Resources/HDVariants so the build keeps the shader variants the game's run-time materials
        /// use (shader_feature keywords survive only where a material in the build has them): each of the game's
        /// graphs as HdLook.Ready makes it, instanced (the forest draws instances), and two-sided where it has a _Cull;
        /// glTFast's HDRP graphs (the models' own materials) opaque, cut out and transparent, one- and two-sided, with
        /// and without an occlusion map. A run-time combination not kept falls back to the nearest kept variant.
        /// </summary>
        /// <summary>The HDRP material features a graph's materials must carry (stage 5: fish and tackle materials); a
        /// saved variant without them means the build would strip the feature.</summary>
        private static readonly (string Graph, string[] Keywords)[] Features =
        {
            ("Fish", new[] { "_MATERIAL_FEATURE_TRANSMISSION", "_MATERIAL_FEATURE_CLEAR_COAT", "_DOUBLESIDED_ON" }),
            ("Tackle", new[] { "_MATERIAL_FEATURE_ANISOTROPY", "_MATERIAL_FEATURE_CLEAR_COAT" }),
            ("TackleTex", new[] { "_MATERIAL_FEATURE_ANISOTROPY", "_MATERIAL_FEATURE_CLEAR_COAT" }),
            ("LitTex", new[] { "_MATERIAL_FEATURE_CLEAR_COAT" }),
            // the factory angler (Game/AnglerMotion): skin scattering, anisotropic hair, the eyes' wet cornea
            ("Skin", new[] { "_MATERIAL_FEATURE_SUBSURFACE_SCATTERING" }),
            ("Hair", new[] { "_MATERIAL_FEATURE_ANISOTROPY", "_DOUBLESIDED_ON" }),
            ("Eye", new[] { "_MATERIAL_FEATURE_CLEAR_COAT" }),
        };

        public static void VariantMaterials()
        {
            const string dir = "Assets/Resources/HDVariants";
            Directory.CreateDirectory(dir);
            ActivateHdrpSubShaders();
            int made = 0;
            void Save(Material m, string name)
            {
                string path = $"{dir}/{name}.mat";
                var old = AssetDatabase.LoadAssetAtPath<Material>(path);
                if (old != null)
                {
                    old.shader = m.shader;
                    old.CopyPropertiesFromMaterial(m);
                    old.shaderKeywords = m.shaderKeywords;
                    old.enableInstancing = m.enableInstancing;
                    EditorUtility.SetDirty(old);
                    UnityEngine.Object.DestroyImmediate(m);
                }
                else
                    AssetDatabase.CreateAsset(m, path);
                made++;
                var saved = AssetDatabase.LoadAssetAtPath<Material>(path);
                Debug.Log($"HDVARIANT {name}: {string.Join(" ", saved.shaderKeywords)}");
                foreach (var (graph, keywords) in Features)
                    if (name == graph || name == graph + "_TwoSided")
                        foreach (var k in keywords.Where(k => !saved.IsKeywordEnabled(k)))
                            Debug.LogError($"HDVARIANT {name}: {k} missing (the build would strip the feature)");
            }
            foreach (var guid in AssetDatabase.FindAssets("t:Shader", new[] { "Assets/Resources/Shaders/HD" }))
            {
                var shader = AssetDatabase.LoadAssetAtPath<Shader>(AssetDatabase.GUIDToAssetPath(guid));
                if (shader == null)
                    continue;
                string name = shader.name.Replace("FS/", "");
                Save(FishingSim.Game.HdLook.Ready(new Material(shader) { enableInstancing = true }), name);
                var two = new Material(shader) { enableInstancing = true };
                if (two.HasProperty("_Cull"))
                {
                    two.SetFloat("_Cull", 0f);
                    Save(FishingSim.Game.HdLook.Ready(two), name + "_TwoSided");
                }
                else
                    UnityEngine.Object.DestroyImmediate(two);
            }
            foreach (var shaderName in new[] { "Shader Graphs/glTF-pbrMetallicRoughness", "Shader Graphs/glTF-unlit" })
            {
                var shader = Shader.Find(shaderName);
                if (shader == null)
                {
                    Debug.LogWarning("glTFast shader missing: " + shaderName);
                    continue;
                }
                string name = shaderName.Replace("Shader Graphs/", "");
                foreach (int surface in new[] { 0, 1, 2 })              // opaque, cut out, transparent
                foreach (bool twoSided in new[] { false, true })
                foreach (bool occlusion in new[] { false, true })
                {
                    if (occlusion && name == "glTF-unlit")
                        continue;
                    var m = new Material(shader) { enableInstancing = true };
                    if (m.HasProperty("_SurfaceType")) m.SetFloat("_SurfaceType", surface == 2 ? 1f : 0f);
                    if (m.HasProperty("_AlphaCutoffEnable")) m.SetFloat("_AlphaCutoffEnable", surface == 1 ? 1f : 0f);
                    if (m.HasProperty("_DoubleSidedEnable")) m.SetFloat("_DoubleSidedEnable", twoSided ? 1f : 0f);
                    if (surface == 2 && m.HasProperty("_BlendMode")) m.SetFloat("_BlendMode", 0f);   // alpha
                    if (occlusion) m.EnableKeyword("_OCCLUSION");
                    HDMaterial.ValidateMaterial(m);
                    Save(m, $"{name}_{(surface == 0 ? "opaque" : surface == 1 ? "cutout" : "transparent")}{(twoSided ? "_2s" : "")}{(occlusion ? "_ao" : "")}");
                }
            }
            // the ground decals' template (Game/GroundDecals: mud, leaves and boot prints by the pier): HDRP/Decal with a
            // colour map (its alpha blends colour, normal and smoothness) and a normal map, metal and AO untouched
            var decalShader = Shader.Find("HDRP/Decal");
            if (decalShader != null)
            {
                string decalPath = $"{dir}/GroundDecal.mat";
                AssetDatabase.DeleteAsset(decalPath);
                var d = new Material(decalShader) { enableInstancing = true };
                d.SetFloat("_AffectAlbedo", 1f);
                d.SetFloat("_AffectNormal", 1f);
                d.SetFloat("_AffectSmoothness", 1f);
                d.SetFloat("_AffectMetal", 0f);
                d.SetFloat("_AffectAO", 0f);
                d.SetFloat("_NormalBlendSrc", 0f);
                d.SetFloat("_MaskBlendSrc", 0f);
                // HDRP sets _COLORMAP/_NORMALMAP from the textures present (also when the asset is saved), so the template
                // holds small placeholder pictures; the game puts its own in their place
                d.SetTexture("_BaseColorMap", Placeholder($"{dir}/GroundDecalColour.asset", new Color32(255, 255, 255, 0), false));
                d.SetTexture("_NormalMap", Placeholder($"{dir}/GroundDecalNormal.asset", new Color32(128, 128, 255, 255), true));
                HDMaterial.ValidateMaterial(d);
                AssetDatabase.CreateAsset(d, decalPath);
                made++;
                Debug.Log($"HDVARIANT GroundDecal: {string.Join(" ", d.shaderKeywords)}");
            }
            else
                Debug.LogWarning("HDRP/Decal shader missing");
            AssetDatabase.SaveAssets();
            Debug.Log($"HDRP variant materials: {made} in {dir}");
        }

        /// <summary>A 4x4 picture of one colour saved as an asset (the decal template's placeholders).</summary>
        private static Texture2D Placeholder(string path, Color32 colour, bool linear)
        {
            AssetDatabase.DeleteAsset(path);
            var t = new Texture2D(4, 4, TextureFormat.RGBA32, false, linear) { name = Path.GetFileNameWithoutExtension(path) };
            var px = new Color32[16];
            for (int i = 0; i < px.Length; i++)
                px[i] = colour;
            t.SetPixels32(px);
            t.Apply(false, false);
            AssetDatabase.CreateAsset(t, path);
            return t;
        }

        /// <summary>
        /// Batch mode runs no render pipeline, so every shader's active subshader is the fallback and HDRP's material
        /// keywords (alpha clip, transparency, two sides) are not valid for it: HDMaterial.ValidateMaterial then sets
        /// none. Naming HDRP as the running pipeline picks the HDRP subshaders, as in the game.
        /// </summary>
        private static void ActivateHdrpSubShaders()
        {
            Shader.globalRenderPipeline = "HDRenderPipeline";
        }

        /// <summary>Imports the game's Shader Graphs, compiles every pass of a material made from each (as the game makes
        /// them: new Material + HDMaterial.ValidateMaterial) and prints the errors; exit 1 when any.</summary>
        public static void CheckShaders()
        {
            if (GraphicsSettings.defaultRenderPipeline is not HDRenderPipelineAsset)
                Pipeline();
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            ActivateHdrpSubShaders();
            int errors = 0;
            string[] only = Environment.GetEnvironmentVariable("FISHSIM_SHADERS")?.Split(',') ?? Array.Empty<string>();
            foreach (var guid in AssetDatabase.FindAssets("t:Shader", new[] { "Assets/Resources/Shaders/HD" }))
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                if (only.Length > 0 && !only.Contains(Path.GetFileNameWithoutExtension(path)))
                    continue;
                var shader = AssetDatabase.LoadAssetAtPath<Shader>(path);
                if (shader == null)
                {
                    Debug.LogError($"HDCHECK {path}: no shader imported");
                    errors++;
                    continue;
                }
                // batch mode has no HDRP running, so the active subshader is the fallback: compile the HDRP subshader's
                // main passes explicitly, with the keywords a validated material gets
                var mat = new Material(shader);
                HDMaterial.ValidateMaterial(mat);
                // plus the global keywords HDRP sets each frame (shadow filter quality, light list)
                string[] keywords = mat.shaderKeywords.Concat(new[] { "PUNCTUAL_SHADOW_MEDIUM", "DIRECTIONAL_SHADOW_MEDIUM", "AREA_SHADOW_MEDIUM", "USE_CLUSTERED_LIGHTLIST", "SCREEN_SPACE_SHADOWS_OFF", "DECALS_3RT" }).ToArray();
                var sd = ShaderUtil.GetShaderData(shader);
                var sub = sd.GetSubshader(0);
                int bad = 0, compiled = 0;
                string[] wanted = { "GBuffer", "Forward", "ForwardOnly", "ShadowCaster", "DepthOnly", "DepthForwardOnly", "MotionVectors", "TransparentDepthPrepass" };
                for (int j = 0; j < sub.PassCount; j++)
                {
                    var pass = sub.GetPass(j);
                    if (!wanted.Contains(pass.Name))
                        continue;
                    // the material's own variant, and the instanced, two-sided one (the forest draws instances; _Cull 0)
                    foreach (var set in new[] { keywords, keywords.Concat(new[] { "INSTANCING_ON", "_DOUBLESIDED_ON" }).ToArray() })
                    foreach (var stage in new[] { ShaderType.Vertex, ShaderType.Fragment })
                    {
                        if (stage == ShaderType.Fragment && !pass.HasShaderStage(ShaderType.Fragment))
                            continue;
                        var info = pass.CompileVariant(stage, set, ShaderCompilerPlatform.D3D, BuildTarget.StandaloneWindows64);
                        compiled++;
                        foreach (var m in info.Messages.Where(m => m.severity == ShaderCompilerMessageSeverity.Error).Take(6))
                        {
                            bad++;
                            Debug.Log($"HDCHECK   {pass.Name} {stage}: {m.file}:{m.line} {m.message} {m.messageDetails}".Replace("\n", " "));
                        }
                        if (!info.Success && bad == 0)
                        {
                            bad++;
                            Debug.Log($"HDCHECK   {pass.Name} {stage}: failed without a message");
                        }
                    }
                }
                errors += bad;
                Debug.Log($"HDCHECK {shader.name}: {compiled} stages compiled, {bad} errors; keywords {string.Join(" ", keywords)}");
                UnityEngine.Object.DestroyImmediate(mat);
            }
            Debug.Log($"HDCHECK done: {errors} errors");
            EditorApplication.Exit(errors > 0 ? 1 : 0);
        }
    }
}

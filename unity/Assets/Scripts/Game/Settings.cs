using System;
using System.Text.RegularExpressions;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// Graphics and control settings (PlayerPrefs). The quality preset (GraphicsQuality.Set in the Godot game) fills in
    /// every graphics option from its column; each option can then be changed on its own ("Własne" when they differ).
    /// On HDRP (docs/GraphicsOverhaul, stage 7) the options drive the global Volume (HdLook.ApplySettings: fog and cloud
    /// quality, SSAO, SSR, SSGI, contact shadows, the sun's shadow map) and the cameras (HdLook.Camera: anti-aliasing,
    /// the upscaler). The 3D resolution and the view distance stay outside the presets, as in the Godot game.
    /// </summary>
    public static class Settings
    {
        public static readonly string[] QualityNames = { "Bardzo niska", "Niska", "Średnia", "Wysoka", "Ultra", "Fotorealistyczna" };
        public const int MaxQuality = 5;
        public static readonly string[] ViewNames = { "Krótki", "Średni", "Daleki" };
        public static readonly int[] FpsLimits = { 30, 60, 90, 120, 144, 0 };
        public static readonly string[] TextureNames = { "1K", "2K", "4K", "8K" };
        public static readonly string[] ShadowNames = { "wyłączone", "niskie", "średnie", "wysokie", "ultra", "maksymalne" };
        public static readonly string[] AANames = { "wyłączone", "FXAA", "SMAA", "TAA" };
        public static readonly string[] PlantNames = { "bez trawy", "mało", "średnio", "dużo" };
        public static readonly string[] AONames = { "wyłączona", "normalna", "wysoka", "maksymalna" };
        public static readonly string[] FogNames = { "wyłączona", "lekka", "realistyczna", "gęsta" };
        public static readonly string[] ReflectionNames = { "tylko niebo", "niskie", "średnie", "wysokie", "maksymalne" };
        public static readonly string[] ColourNames = { "realistyczne", "nordyckie" };
        public static readonly string[] LevelNames = { "niska", "średnia", "wysoka", "maksymalna" };
        public static readonly string[] ContactNames = { "wyłączone", "normalne", "wysokie" };
        public static readonly string[] GiNames = { "wyłączone", "normalne", "wysokie", "najwyższe" };
        public static readonly string[] DetailNames = { "bardzo niska", "niska", "średnia", "wysoka", "ultra", "maksymalna" };
        /// <summary>The 3D resolution (percent of the screen) the upscaler (HdLook: DLSS, FSR 2 or TAA Upscale) brings up to the screen.</summary>
        public static readonly int[] RenderScales = { 100, 85, 77, 67, 58, 50 };

        /// <summary>Each option's value per preset (Bardzo niska .. Fotorealistyczna).</summary>
        private static readonly int[] PTextures = { 0, 0, 1, 2, 3, 3 }, PShadows = { 0, 1, 2, 3, 4, 5 }, PContact = { 0, 0, 0, 1, 2, 2 },
            PAA = { 0, 1, 2, 3, 3, 3 }, PPlants = { 0, 1, 2, 3, 3, 3 }, PAO = { 0, 0, 1, 1, 2, 3 }, PGi = { 0, 0, 0, 0, 1, Environment.GetEnvironmentVariable("FISHSIM_FOTO_SSGI") == "half" ? 2 : 3 },
            PBloom = { 0, 0, 1, 1, 1, 1 }, PShafts = { 0, 0, 1, 1, 1, 1 }, PFog = { 1, 2, 2, 2, 2, 2 }, PVolFog = { 0, 0, 1, 1, 1, 1 },
            PFogQuality = { 0, 0, 0, 1, 2, 3 }, PClouds = { 0, 0, 1, 2, 2, 3 }, PReflections = { 0, 0, 1, 2, 3, 4 },
            PSharpen = { 0, 0, 1, 1, 1, 1 }, PDetail = { 0, 1, 2, 3, 4, 5 };

        /// <summary>LOD bias by the model detail option (QualitySettings.lodBias; HDRP's frame settings read it).</summary>
        private static readonly float[] LodBiases = { 0.7f, 1f, 1.4f, 2f, 2.5f, 3.5f };

        /// <summary>The sun's shadow map (pixels per cascade), reach (m) and cascades by the shadow option.</summary>
        public static int ShadowResolution => Shadows switch { 0 => 0, 1 => 1024, 2 => 2048, 3 => 2048, _ => 4096 };
        public static float ShadowDistance => Shadows switch { 0 => 0f, 1 => 40f, 2 => 70f, 3 => 110f, 4 => 160f, _ => 250f };
        public static int ShadowCascades => Shadows switch { <= 1 => 1, 2 => 2, _ => 4 };

        private static int _quality = 3;

        /// <summary>Setting the preset sets every graphics option from it.</summary>
        public static int Quality
        {
            get => _quality;
            set
            {
                _quality = Mathf.Clamp(value, 0, MaxQuality);
                Textures = PTextures[_quality];
                Shadows = PShadows[_quality];
                ContactShadows = PContact[_quality];
                AntiAliasing = PAA[_quality];
                Plants = PPlants[_quality];
                AO = PAO[_quality];
                GI = PGi[_quality];
                Bloom = PBloom[_quality] == 1;
                SunShafts = PShafts[_quality] == 1;
                Fog = PFog[_quality];
                VolumetricFog = PVolFog[_quality] == 1;
                FogQuality = PFogQuality[_quality];
                Clouds = PClouds[_quality];
                Reflections = PReflections[_quality];
                Sharpen = PSharpen[_quality] == 1;
                Detail = PDetail[_quality];
                // the 3D resolution follows only Fotorealistyczna's own choice: set on entering it, back to native on
                // leaving it unless changed by hand in between (the other presets keep what the player picked)
                if (PresetRenderScale(_quality) is var scale && scale > 0)
                {
                    _renderScale = scale;
                    _scaleByPreset = true;
                }
                else if (_scaleByPreset)
                {
                    _renderScale = 0;
                    _scaleByPreset = false;
                }
            }
        }

        public static int View { get; set; } = 2;
        public static int Fps { get; set; } = 5;
        public static bool VSync { get; set; } = true;
        public static bool Fullscreen { get; set; } = true;
        public static float Mouse { get; set; } = 2.2f;

        /// <summary>The first-person view glances down at the reel while the hands prepare a cast (on by default).</summary>
        public static bool ReelGlance { get; set; } = true;

        /// <summary>The float seen close up in a small window while it is in the water (FloatPreview; on by default).</summary>
        public static bool FloatPreview { get; set; } = true;

        /// <summary>The cast's animation: Meshy v07 (on by default) or the earlier V0.5 clips (AnglerMotion.WantCastV07).</summary>
        public static bool CastAnimV07 { get; set; } = true;

        /// <summary>0 = 1K, 1 = 2K, 2 = 4K, 3 = 8K painted and photographed textures (applies at the next map load).</summary>
        public static int Textures { get; set; } = 2;
        /// <summary>Sun shadows: off, low .. maximum (map size, reach, cascades: <see cref="ShadowResolution"/>).</summary>
        public static int Shadows { get; set; } = 3;
        /// <summary>The Built-in game's soft/hard shadow switch. HDRP always filters the shadows (PCF), so it is kept
        /// only for the saved settings and no longer shown.</summary>
        public static bool SoftShadows { get; set; } = true;
        /// <summary>HDRP's contact shadows (screen-space, the small gaps the shadow map misses): off, normal, high.</summary>
        public static int ContactShadows { get; set; } = 1;
        public static int AntiAliasing { get; set; } = 3;
        /// <summary>Grass and small plants: how far and how dense.</summary>
        public static int Plants { get; set; } = 3;
        /// <summary>Ambient occlusion: off, normal (half resolution), high (full), maximum (more steps).</summary>
        public static int AO { get; set; } = 1;
        /// <summary>Screen-space global illumination (light bounced off the ground and the leaves): off, normal, high.</summary>
        public static int GI { get; set; }
        public static bool Bloom { get; set; } = true;
        public static bool SunShafts { get; set; } = true;
        /// <summary>Distance haze and mist: off, light, realistic, dense.</summary>
        public static int Fog { get; set; } = 2;
        /// <summary>Height fog lying in the hollows and over the water, lit by the sun (forward scattering).</summary>
        public static bool VolumetricFog { get; set; } = true;
        /// <summary>The volumetric fog's voxel budget and filtering: low .. maximum.</summary>
        public static int FogQuality { get; set; } = 1;
        /// <summary>The volumetric clouds' ray-marching steps and cloud shadows: low .. maximum.</summary>
        public static int Clouds { get; set; } = 2;
        /// <summary>Reflections (0 = the sky only): the lake's planar mirror (WaterLook) and HDRP's SSR on opaque surfaces.</summary>
        public static int Reflections { get; set; } = 2;
        /// <summary>Model detail: the LOD bias (how far the full models stay before their lighter copies).</summary>
        public static int Detail { get; set; } = 3;
        /// <summary>Index into <see cref="RenderScales"/> (0 = native).</summary>
        public static int RenderScale
        {
            get => _renderScale;
            set
            {
                _renderScale = value;
                _scaleByPreset = false;
            }
        }

        private static int _renderScale;
        private static bool _scaleByPreset;

        /// <summary>Fotorealistyczna's own 3D resolution on an NVIDIA RTX card: 67 % brought up by DLSS Quality (at 2560x1440
        /// on an RTX 3080 ~8 ms of the ~31 ms frame, the picture as at the native resolution with TAA: Smoke perfhd
        /// "compare dlss"); FISHSIM_FOTO_NATIVE=1 keeps the native resolution.</summary>
        public const int FotoRenderScale = 3;

        /// <summary>An NVIDIA RTX card (DLSS needs its tensor cores): the name says RTX (GeForce RTX, RTX A-series, Quadro RTX).</summary>
        public static bool RtxCard =>
            SystemInfo.graphicsDeviceVendorID == 0x10DE && SystemInfo.graphicsDeviceName.IndexOf("RTX", StringComparison.OrdinalIgnoreCase) >= 0
            && Environment.GetEnvironmentVariable("FISHSIM_FOTO_NATIVE") != "1";

        /// <summary>The 3D resolution a preset brings: Fotorealistyczna DLSS Quality on an RTX card, the others keep the option.</summary>
        public static int PresetRenderScale(int quality) => quality >= MaxQuality && RtxCard ? FotoRenderScale : 0;
        /// <summary>0 = realistic (neutral grade), 1 = the Nordic grade (teal shadows, warm light).</summary>
        public static int Colours { get; set; } = 0;
        public static bool Vignette { get; set; } = true;
        public static bool Sharpen { get; set; } = true;

        public static float RenderPercent => RenderScales[Mathf.Clamp(RenderScale, 0, RenderScales.Length - 1)];
        public static float LodBias => LodBiases[Mathf.Clamp(Detail, 0, LodBiases.Length - 1)];

        /// <summary>Raised by Apply: the sky, the water and the post read their options again.</summary>
        public static event Action? Changed;

        /// <summary>The options differ from the preset's column.</summary>
        public static bool Custom =>
            Textures != PTextures[_quality] || Shadows != PShadows[_quality] || ContactShadows != PContact[_quality] ||
            AntiAliasing != PAA[_quality] || Plants != PPlants[_quality] || AO != PAO[_quality] || GI != PGi[_quality] ||
            Bloom != (PBloom[_quality] == 1) || SunShafts != (PShafts[_quality] == 1) || Fog != PFog[_quality] ||
            VolumetricFog != (PVolFog[_quality] == 1) || FogQuality != PFogQuality[_quality] || Clouds != PClouds[_quality] ||
            Reflections != PReflections[_quality] || Sharpen != (PSharpen[_quality] == 1) || Detail != PDetail[_quality];

        public static float FogFactor => Fog switch { 0 => 0f, 1 => 0.55f, 2 => 1f, _ => 1.7f };
        public static float SsrSteps => Reflections switch { 0 => 0f, 1 => 12f, 2 => 20f, 3 => 32f, _ => 48f };

        /// <summary>
        /// An integrated graphics chip (shared memory): Intel UHD/Iris/HD (not Arc), AMD's APU "Radeon Graphics" / Vega,
        /// or under 2 GB of video memory. Unity has no flag for it (Godot asked RenderingServer.GetVideoAdapterType()).
        /// </summary>
        public static bool IntegratedGpu(string name, int memoryMb)
        {
            if (memoryMb > 0 && memoryMb < 2048)
                return true;
            if (Regex.IsMatch(name, @"Intel", RegexOptions.IgnoreCase) && !Regex.IsMatch(name, @"\bArc\b", RegexOptions.IgnoreCase))
                return true;
            return Regex.IsMatch(name, @"AMD Radeon(\(TM\))? (Graphics|Vega \d+|\d{3}M)\b|Radeon\(TM\) Graphics|Vega \d+ Graphics", RegexOptions.IgnoreCase);
        }

        /// <summary>
        /// The first start's preset and 3D resolution by the graphics card (Godot: GraphicsQuality.PickedForIntegratedGpu):
        /// an integrated chip -> Low at 67 % (FSR 2 / TAA Upscale), else by video memory: under 4 GB Low, under 6 GB
        /// Medium, under 12 GB High (the RTX 3080 10 GB), 12 GB and more Ultra. Photorealistic is never picked by itself.
        /// </summary>
        public static (int Quality, int RenderScale) FirstStart(string name, int memoryMb)
        {
            if (IntegratedGpu(name, memoryMb))
                return (1, 3);
            if (memoryMb < 4000)
                return (1, 0);
            if (memoryMb < 6000)
                return (2, 0);
            return memoryMb < 12000 ? (3, 0) : (4, 0);
        }

        public static void Load()
        {
            if (!PlayerPrefs.HasKey("quality"))
            {
                var (q, scale) = FirstStart(SystemInfo.graphicsDeviceName, SystemInfo.graphicsMemorySize);
                Debug.Log($"SETTINGS first start: {SystemInfo.graphicsDeviceName}, {SystemInfo.graphicsMemorySize} MB" +
                          $"{(IntegratedGpu(SystemInfo.graphicsDeviceName, SystemInfo.graphicsMemorySize) ? " (integrated)" : "")} -> {QualityNames[q]}, 3D {RenderScales[scale]} %");
                PlayerPrefs.SetInt("quality", q);
                PlayerPrefs.SetInt("g_scale", scale);
            }
            Quality = Mathf.Clamp(PlayerPrefs.GetInt("quality", 3), 0, MaxQuality);
            // missing keys follow the preset (the setter above filled them in)
            Textures = Mathf.Clamp(PlayerPrefs.GetInt("g_textures", Textures), 0, 3);
            Shadows = Mathf.Clamp(PlayerPrefs.GetInt("g_shadows", Shadows), 0, ShadowNames.Length - 1);
            SoftShadows = PlayerPrefs.GetInt("g_soft", SoftShadows ? 1 : 0) == 1;
            ContactShadows = Mathf.Clamp(PlayerPrefs.GetInt("g_contact", ContactShadows), 0, ContactNames.Length - 1);
            AntiAliasing = Mathf.Clamp(PlayerPrefs.GetInt("g_aa", AntiAliasing), 0, 3);
            Plants = Mathf.Clamp(PlayerPrefs.GetInt("g_plants", Plants), 0, 3);
            AO = Mathf.Clamp(PlayerPrefs.GetInt("g_ao", AO), 0, AONames.Length - 1);
            GI = Mathf.Clamp(PlayerPrefs.GetInt("g_gi", GI), 0, GiNames.Length - 1);
            // "wysokie" saved before 0.22.4 was full resolution, now "najwyższe" (once; the key marks it done)
            if (!PlayerPrefs.HasKey("g_gi_full"))
            {
                if (PlayerPrefs.GetInt("g_gi", 0) == 2)
                    GI = 3;
                PlayerPrefs.SetInt("g_gi_full", 1);
            }
            Bloom = PlayerPrefs.GetInt("g_bloom", Bloom ? 1 : 0) == 1;
            SunShafts = PlayerPrefs.GetInt("g_shafts", SunShafts ? 1 : 0) == 1;
            Fog = Mathf.Clamp(PlayerPrefs.GetInt("g_fog", Fog), 0, 3);
            VolumetricFog = PlayerPrefs.GetInt("g_volfog", VolumetricFog ? 1 : 0) == 1;
            FogQuality = Mathf.Clamp(PlayerPrefs.GetInt("g_fogq", FogQuality), 0, LevelNames.Length - 1);
            Clouds = Mathf.Clamp(PlayerPrefs.GetInt("g_clouds", Clouds), 0, LevelNames.Length - 1);
            Reflections = Mathf.Clamp(PlayerPrefs.GetInt("g_reflections", Reflections), 0, ReflectionNames.Length - 1);
            Detail = Mathf.Clamp(PlayerPrefs.GetInt("g_detail", Detail), 0, DetailNames.Length - 1);
            RenderScale = Mathf.Clamp(PlayerPrefs.GetInt("g_scale", 0), 0, RenderScales.Length - 1);
            // Fotorealistyczna saved before its DLSS default (0.22.4): once, the native 3D resolution becomes DLSS Quality
            // on an RTX card (the player can set 100 % again; the key marks it done)
            if (!PlayerPrefs.HasKey("g_foto_dlss"))
            {
                if (Quality >= MaxQuality && RenderScale == 0 && PresetRenderScale(Quality) > 0)
                {
                    _renderScale = PresetRenderScale(Quality);
                    _scaleByPreset = true;
                }
                PlayerPrefs.SetInt("g_foto_dlss", 1);
            }
            Colours = Mathf.Clamp(PlayerPrefs.GetInt("g_colours", Colours), 0, 1);
            Vignette = PlayerPrefs.GetInt("g_vignette", Vignette ? 1 : 0) == 1;
            Sharpen = PlayerPrefs.GetInt("g_sharpen", Sharpen ? 1 : 0) == 1;
            View = Mathf.Clamp(PlayerPrefs.GetInt("view", 2), 0, 2);
            Fps = Mathf.Clamp(PlayerPrefs.GetInt("fps", 5), 0, FpsLimits.Length - 1);
            VSync = PlayerPrefs.GetInt("vsync", 1) == 1;
            Fullscreen = PlayerPrefs.GetInt("fullscreen", 1) == 1;
            Mouse = PlayerPrefs.GetFloat("mouse", 2.2f);
            ReelGlance = PlayerPrefs.GetInt("reel_glance", 1) == 1;
            FloatPreview = PlayerPrefs.GetInt("float_preview", 1) == 1;
            CastAnimV07 = PlayerPrefs.GetInt("cast_anim_v07", 1) == 1;
        }

        public static void Save()
        {
            PlayerPrefs.SetInt("quality", Quality);
            PlayerPrefs.SetInt("g_textures", Textures);
            PlayerPrefs.SetInt("g_shadows", Shadows);
            PlayerPrefs.SetInt("g_soft", SoftShadows ? 1 : 0);
            PlayerPrefs.SetInt("g_contact", ContactShadows);
            PlayerPrefs.SetInt("g_aa", AntiAliasing);
            PlayerPrefs.SetInt("g_plants", Plants);
            PlayerPrefs.SetInt("g_ao", AO);
            PlayerPrefs.SetInt("g_gi", GI);
            PlayerPrefs.SetInt("g_bloom", Bloom ? 1 : 0);
            PlayerPrefs.SetInt("g_shafts", SunShafts ? 1 : 0);
            PlayerPrefs.SetInt("g_fog", Fog);
            PlayerPrefs.SetInt("g_volfog", VolumetricFog ? 1 : 0);
            PlayerPrefs.SetInt("g_fogq", FogQuality);
            PlayerPrefs.SetInt("g_clouds", Clouds);
            PlayerPrefs.SetInt("g_reflections", Reflections);
            PlayerPrefs.SetInt("g_detail", Detail);
            PlayerPrefs.SetInt("g_scale", RenderScale);
            PlayerPrefs.SetInt("g_colours", Colours);
            PlayerPrefs.SetInt("g_vignette", Vignette ? 1 : 0);
            PlayerPrefs.SetInt("g_sharpen", Sharpen ? 1 : 0);
            PlayerPrefs.SetInt("view", View);
            PlayerPrefs.SetInt("fps", Fps);
            PlayerPrefs.SetInt("vsync", VSync ? 1 : 0);
            PlayerPrefs.SetInt("fullscreen", Fullscreen ? 1 : 0);
            PlayerPrefs.SetFloat("mouse", Mouse);
            PlayerPrefs.SetInt("reel_glance", ReelGlance ? 1 : 0);
            PlayerPrefs.SetInt("float_preview", FloatPreview ? 1 : 0);
            PlayerPrefs.SetInt("cast_anim_v07", CastAnimV07 ? 1 : 0);
            PlayerPrefs.Save();
        }

        public static void Apply(Camera? camera)
        {
            // the smoke never waits for the screen (BackgroundRun: a monitor asleep at night held the loading at 4 fps)
            bool free = BackgroundRun.Free;
            QualitySettings.vSyncCount = VSync && !free ? 1 : 0;
            Application.targetFrameRate = FpsLimits[Fps] == 0 || free ? -1 : FpsLimits[Fps];
            // (HDRP's shadows are the Volume's and the sun's HDRP data: HdLook.ApplySettings; the Built-in values stay for
            // the code that reads them: Forest's tree shadow reach)
            QualitySettings.shadows = Shadows == 0 ? ShadowQuality.Disable : ShadowQuality.All;
            QualitySettings.shadowDistance = ShadowDistance;
            QualitySettings.shadowCascades = ShadowCascades;
            QualitySettings.antiAliasing = 0;   // HDRP: MSAA is a frame setting (off); the AA option is the camera's post AA
            QualitySettings.anisotropicFiltering = Textures >= 1 ? AnisotropicFiltering.ForceEnable : AnisotropicFiltering.Enable;
            QualitySettings.softParticles = false;
            QualitySettings.lodBias = LodBias;
            if (Screen.fullScreen != Fullscreen)
            {
                Screen.fullScreenMode = Fullscreen ? FullScreenMode.FullScreenWindow : FullScreenMode.Windowed;
                Screen.fullScreen = Fullscreen;
            }
            if (camera != null)
            {
                float far = View switch { 0 => 350f, 1 => 700f, _ => 1400f };
                // the backdrop's ranges (Game/Backdrop) reach 14 km; everything else ends at the view distance
                camera.farClipPlane = Backdrop.Reach;
                var distances = new float[32];
                for (int i = 0; i < distances.Length; i++)
                    distances[i] = i == Backdrop.Layer || i == Forest.HorizonLayer ? 0f : far;
                camera.layerCullDistances = distances;
                camera.allowMSAA = false;
            }
            HdLook.ApplySettings();
            Changed?.Invoke();
        }
    }
}

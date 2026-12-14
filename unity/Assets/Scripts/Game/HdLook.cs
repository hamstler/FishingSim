using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Game
{
    /// <summary>
    /// The game on HDRP (docs/GraphicsOverhaul, stage 2): one global Volume made at run time with the look that the
    /// Built-in game drew itself (FS/Sky, unity fog, PostFx): HDRP's physically based sky, volumetric clouds, fog
    /// (volumetric with the "height fog" option), automatic exposure, ACES, bloom, vignette, ambient occlusion,
    /// screen-space reflections, contact shadows and the shadow distance. DayCycle drives the sky, clouds, fog and
    /// exposure; Settings.Apply (through <see cref="ApplySettings"/>) the options. Also the cameras' and lights' HDRP
    /// data, and the game's materials' HDRP keywords (<see cref="Ready"/>).
    /// </summary>
    public static class HdLook
    {
        /// <summary>Lumen per unit of the Built-in game's point light intensity (a campfire 2.2 -> ~1500 lm).</summary>
        public const float LumenPerUnit = 700f;

        /// <summary>Lux of the sun at the Built-in intensity 1.9 (a clear noon) and per unit of the moon's.</summary>
        public const float SunLux = 120000f, MoonLuxPerUnit = 0.8f;

        /// <summary>
        /// The automatic exposure's band at full night (EV100, after the compensation; DayCycle blends it towards the
        /// day's -4..16 as the sun rises). A narrow band: with -4 as the floor, a view away from the moon (the ground,
        /// the far shore) was brightened four stops into a blue daytime sky with white clouds, and the exposure jumped
        /// between that and black as the view turned (Fable's review, 0.21). FISHSIM_NIGHT_EV="min,max" overrides it
        /// for the smoke's calibration.
        /// </summary>
        public static readonly float NightEvMin = NightEv(0, -2.7f), NightEvMax = NightEv(1, -1.0f);

        /// <summary>Stops the night band opens by under a full cover (DayCycle; FISHSIM_NIGHT_CLOUD_EV for the smoke).</summary>
        public static readonly float NightCloudEv = float.TryParse(System.Environment.GetEnvironmentVariable("FISHSIM_NIGHT_CLOUD_EV"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float cloudEv) ? cloudEv : 1.6f;

        private static float NightEv(int index, float fallback)
        {
            var parts = System.Environment.GetEnvironmentVariable("FISHSIM_NIGHT_EV")?.Split(',');
            return parts != null && parts.Length == 2 && float.TryParse(parts[index], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float v) ? v : fallback;
        }

        private static Volume? _volume;

        public static VisualEnvironment Environment { get; private set; } = null!;
        public static PhysicallyBasedSky Sky { get; private set; } = null!;
        public static VolumetricClouds Clouds { get; private set; } = null!;
        public static Fog Fog { get; private set; } = null!;
        public static Exposure Exposure { get; private set; } = null!;
        public static Bloom Bloom { get; private set; } = null!;

        private static MotionBlur? _motionBlur;

        /// <summary>The world's profile holds motion blur at 0 (the smoke).</summary>
        public static bool MotionBlurOff => _motionBlur != null && _motionBlur.intensity.overrideState && _motionBlur.intensity.value <= 0f;
        public static Vignette Vignette { get; private set; } = null!;
        public static ScreenSpaceAmbientOcclusion Ao { get; private set; } = null!;
        public static ScreenSpaceReflection Ssr { get; private set; } = null!;
        public static GlobalIllumination Ssgi { get; private set; } = null!;
        public static ContactShadows Contact { get; private set; } = null!;
        public static HDShadowSettings Shadows { get; private set; } = null!;
        public static ColorAdjustments Colour { get; private set; } = null!;
        public static SplitToning Grade { get; private set; } = null!;

        /// <summary>The global Volume (made once, kept across scenes).</summary>
        public static Volume Ensure()
        {
            if (_volume != null)
                return _volume;
            var go = new GameObject("HDRP Look");
            Object.DontDestroyOnLoad(go);
            _volume = go.AddComponent<Volume>();
            _volume.isGlobal = true;
            _volume.priority = 10f;
            var p = ScriptableObject.CreateInstance<VolumeProfile>();
            p.name = "Game look";
            _volume.sharedProfile = p;

            Environment = p.Add<VisualEnvironment>(true);
            Environment.skyType.Override((int)SkyType.PhysicallyBased);
            Environment.skyAmbientMode.Override(SkyAmbientMode.Dynamic);
            Sky = p.Add<PhysicallyBasedSky>(true);
            Sky.aerosolDensity.Override(0.15f);          // a Central European summer haze (the prototype's look)
            Clouds = p.Add<VolumetricClouds>(true);
            Clouds.enable.Override(true);
            Fog = p.Add<Fog>(true);
            Fog.enabled.Override(true);
            Fog.meanFreePath.Override(1100f);
            Fog.baseHeight.Override(0f);
            Fog.maximumHeight.Override(150f);
            Fog.enableVolumetricFog.Override(true);
            Exposure = p.Add<Exposure>(true);
            Exposure.mode.Override(ExposureMode.AutomaticHistogram);
            Exposure.limitMin.Override(-4f);
            Exposure.limitMax.Override(16f);
            Exposure.compensation.Override(0.8f);
            Exposure.adaptationSpeedDarkToLight.Override(3f);
            Exposure.adaptationSpeedLightToDark.Override(1.5f);
            var tone = p.Add<Tonemapping>(true);
            tone.mode.Override(TonemappingMode.ACES);
            Bloom = p.Add<Bloom>(true);
            Bloom.intensity.Override(0.15f);
            Vignette = p.Add<Vignette>(true);
            Vignette.intensity.Override(0.18f);
            Vignette.smoothness.Override(0.5f);
            Ao = p.Add<ScreenSpaceAmbientOcclusion>(true);
            Ao.intensity.Override(0.6f);
            Ssr = p.Add<ScreenSpaceReflection>(true);
            Ssr.enabled.Override(true);
            Ssr.enabledTransparent.Override(true);
            Ssgi = p.Add<GlobalIllumination>(true);
            Ssgi.enable.Override(false);
            Contact = p.Add<ContactShadows>(true);
            Contact.enable.Override(true);
            Shadows = p.Add<HDShadowSettings>(true);
            Shadows.maxShadowDistance.Override(110f);
            Colour = p.Add<ColorAdjustments>(true);
            Grade = p.Add<SplitToning>(true);
            // no motion blur: HDRP's default profile blurs motion at intensity 0.5, which the world's profile never
            // overrode, so the picture smeared as the rod swung and the view turned (the user's play test of 0.22)
            _motionBlur = p.Add<MotionBlur>(true);
            _motionBlur.intensity.Override(0f);
            // the 3D resolution option: HDRP asks this each frame for the render size of the cameras that allow dynamic
            // resolution (Camera below); DLSS / FSR 2 / TAA Upscale bring the picture up to the screen
            DynamicResolutionHandler.SetDynamicResScaler(() => Settings.RenderPercent, DynamicResScalePolicyType.ReturnsPercentage);
            ApplySettings();
            SnapExposure();
            return _volume;
        }

        private static int _snapFrames;

        /// <summary>
        /// The exposure jumps to the scene's at once for a few frames (a new map, a skip of the clock, a cut to another
        /// place): HDRP's eye adaptation otherwise takes seconds to come out of a bright noon into the night.
        /// </summary>
        public static void SnapExposure(int frames = 8)
        {
            if (_volume == null)
                return;
            Exposure.adaptationMode.Override(AdaptationMode.Fixed);
            _snapFrames = Mathf.Max(_snapFrames, frames);
            RedrawShadows();
        }

        /// <summary>Once a frame (DayCycle): back to the eye's gradual adaptation after a snap; the fog's grid follows the window.</summary>
        public static void Tick()
        {
            if (_snapFrames > 0 && --_snapFrames == 0)
                Exposure.adaptationMode.Override(AdaptationMode.Progressive);
            if (_volume != null && FogRenderHeight() != _fogFitHeight)
                FitFogGrid();
            TickCascades();
        }

        /// <summary>
        /// The sun's two nearest shadow cascades are drawn every frame, the third every second frame and the fourth every
        /// fourth (HDRP's on-demand shadows: a cascade not redrawn keeps its map and, through the camera's offset, its place
        /// in the world), on Ultra and Fotorealistyczna. On Fotorealistyczna at 1440p the land view's sun shadows cost
        /// ~10 ms of GPU, most of it the forest in the far cascades. Every cascade is drawn again at once after a jump: the
        /// camera moved over 1 m or turned over 2.5 degrees in a frame (a teleport, a cut, a new map, stepping into the boat,
        /// a quick turn), the sun moved over 0.25 degrees (a skip of the clock), the cascades changed, or
        /// <see cref="RedrawShadows"/> asked for it (SnapExposure: a new map, a cut).
        /// FISHSIM_SHADOW_STAGGER=0/1 (and the smoke's A/B) override the quality's choice.
        /// </summary>
        internal static bool? StaggerOverride = System.Environment.GetEnvironmentVariable("FISHSIM_SHADOW_STAGGER") switch
        {
            "1" => true,
            "0" => false,
            _ => null,
        };

        internal static bool StaggerCascades => StaggerOverride ?? Settings.Quality >= 4;

        /// <summary>
        /// Fotorealistyczna (round 3): the second cascade too every other frame (odd frames, the third on even ones); the land
        /// view -1.0 ms at 2560x1440, the same picture in a frozen A/B while the view turns (smoke perfhd "compare stagger1").
        /// FISHSIM_SHADOW_STAGGER1=0/1 overrides it.
        /// </summary>
        internal static bool? StaggerSecondOverride = System.Environment.GetEnvironmentVariable("FISHSIM_SHADOW_STAGGER1") switch
        {
            "1" => true,
            "0" => false,
            _ => null,
        };

        internal static bool StaggerSecond => StaggerSecondOverride ?? Settings.Quality >= Settings.MaxQuality;

        /// <summary>Jumps since the start (the smoke checks a teleport forces a full redraw).</summary>
        internal static int ShadowRedraws;

        private static Light? _staggerSun;
        private static HDAdditionalLightData? _staggerHd;
        private static bool _staggered, _redrawAll;
        private static int _staggerFrame, _staggerCascades;
        private static Vector3 _staggerCamPos, _staggerCamFwd, _staggerSunFwd;

        /// <summary>Every shadow cascade drawn again next frame (a cut, a new place, a new map).</summary>
        public static void RedrawShadows() => _redrawAll = true;

        private static void TickCascades()
        {
            var sun = RenderSettings.sun;
            if (sun == null)
                return;
            if (sun != _staggerSun)
            {
                if (_staggerHd != null && _staggered)
                    _staggerHd.shadowUpdateMode = ShadowUpdateMode.EveryFrame;
                _staggerSun = sun;
                _staggerHd = Light(sun);
                _staggered = false;
            }
            var hd = _staggerHd!;
            int cascades = Settings.ShadowCascades;
            bool on = StaggerCascades && Settings.Shadows > 0 && cascades >= 3;
            if (on != _staggered)
            {
                hd.shadowUpdateMode = on ? ShadowUpdateMode.OnDemand : ShadowUpdateMode.EveryFrame;
                _staggered = on;
                _redrawAll = true;
            }
            if (!on)
                return;
            // a jump: the camera or the sun moved too far for a cascade drawn up to three frames ago
            var cam = UnityEngine.Camera.main;
            bool jump = _redrawAll || cascades != _staggerCascades;
            if (cam != null)
            {
                var t = cam.transform;
                if ((t.position - _staggerCamPos).sqrMagnitude > 1f || Vector3.Dot(t.forward, _staggerCamFwd) < 0.99905f)
                    jump = true;
                _staggerCamPos = t.position;
                _staggerCamFwd = t.forward;
            }
            var sunFwd = sun.transform.forward;
            if (Vector3.Dot(sunFwd, _staggerSunFwd) < 0.99999f)
                jump = true;
            _staggerSunFwd = sunFwd;
            _staggerCascades = cascades;
            _redrawAll = false;
            if (jump)
            {
                hd.RequestShadowMapRendering();
                ShadowRedraws++;
                _staggerFrame = 0;
                return;
            }
            int f = ++_staggerFrame;
            hd.RequestSubShadowMapRendering(0);
            if (!StaggerSecond || (f & 1) == 1)
                hd.RequestSubShadowMapRendering(1);
            if ((f & 1) == 0)
                hd.RequestSubShadowMapRendering(2);
            if (cascades >= 4 && (f & 3) == 1)
                hd.RequestSubShadowMapRendering(3);
        }

        /// <summary>
        /// Smoke (perfhd A/B): the volumetric fog's voxel grid by the screen's size as HDRP makes it (0.22.3) instead of
        /// at most the grid a 1080p screen gets (<see cref="FitFogGrid"/>).
        /// </summary>
        /// <summary>Fotorealistyczna's lighter fog (0.22.4): the Gaussian filter only and <see cref="FotoSliceShare"/> of the
        /// slices along the view (217 -> 130 over the 128 m), the screen grid kept; FISHSIM_FOTO_FOG=old keeps 0.22.3's.</summary>
        internal static bool FotoFogLight = System.Environment.GetEnvironmentVariable("FISHSIM_FOTO_FOG") != "old";

        /// <summary>The share of the slices Fotorealistyczna's fog keeps (the slices along the view: 217 -> 130 saved 7-11 ms at
        /// 2560x1440 on an RTX 3080, round 3's 130 -> 98 another 0.3 ms on land; the haze the same in frozen A/Bs: Smoke
        /// perfhd "compare fogslices", "fogslices75"). FISHSIM_FOTO_FOG_SLICES=130 keeps round 2's.</summary>
        internal static float FotoSliceShare = System.Environment.GetEnvironmentVariable("FISHSIM_FOTO_FOG_SLICES") == "130" ? 0.6f : 0.45f;

        internal static bool FogGridFromScreen = System.Environment.GetEnvironmentVariable("FISHSIM_FOG_GRID") == "screen";

        /// <summary>The screen height whose fog grid every larger screen keeps.</summary>
        private const int FogReferenceHeight = 1080;

        private static int _fogFitHeight = -1;

        private static int FogRenderHeight() =>
            Mathf.RoundToInt(Screen.height * (Settings.RenderPercent < 100f ? Settings.RenderPercent * 0.01f : 1f));

        /// <summary>
        /// The volumetric fog's grid (HDRP's quality level, or the custom budget of the maximum step) and, on a screen
        /// taller than 1080 lines, the same grid in angle as 1080p has. HDRP sizes the grid by the screen: at 2560x1440
        /// Ultra froze 27 M voxels (533x300x170) where 1080p has 15 M, Fotorealistyczna 49 M; the fog cost Ultra
        /// ~17 ms and Fotorealistyczna ~50 ms of GPU on an RTX 3080 (Smoke perfhd). The fog is smooth and denoised:
        /// with a 1080p grid it looks as at 1080p (the voxels a third wider on screen, the slices along the view as
        /// they were). The grid is set by hand (Manual: HDRP's own Balance formula for the screen fraction and the
        /// slices, the fraction times 1080 / height).
        /// </summary>
        private static void FitFogGrid()
        {
            int h = FogRenderHeight();
            _fogFitHeight = h;
            Fog.quality.Override(Settings.FogQuality >= 3 ? CustomQuality : Settings.FogQuality);
            Fog.fogControlMode = FogControl.Balance;
            if (Settings.FogQuality >= 3)
            {
                Fog.volumetricFogBudget = 0.85f;
                Fog.resolutionDepthRatio = 0.5f;
            }
            if (FogGridFromScreen || h <= FogReferenceHeight && !(Settings.FogQuality >= 3 && FotoFogLight))
                return;
            // HDRP's Balance (HDRenderPipeline.ComputeVolumetricFogSliceCountAndScreenFraction) with the level's values
            float budget = Fog.volumetricFogBudget, ratio = Fog.resolutionDepthRatio;
            const float minPercent = 6.25f, maxPercent = 50f;
            float percent = Mathf.Lerp(minPercent, (1f - ratio) * (maxPercent - minPercent) + minPercent, budget);
            int slices = (int)Mathf.Lerp(1f, Mathf.Max(1f, ratio * 512f), budget);
            Fog.quality.Override(CustomQuality);
            Fog.volumetricFogBudget = budget;
            Fog.resolutionDepthRatio = ratio;
            Fog.fogControlMode = FogControl.Manual;
            if (Settings.FogQuality >= 3 && FotoFogLight)
                slices = Mathf.RoundToInt(slices * FotoSliceShare);
            Fog.screenResolutionPercentage.Override(Mathf.Max(minPercent, percent * Mathf.Min(1f, (float)FogReferenceHeight / h)));
            Fog.volumeSliceCount.Override(slices);
        }

        /// <summary>
        /// The graphics options (Settings) onto the Volume (docs/GraphicsOverhaul, stage 7: the presets Bardzo niska ..
        /// Fotorealistyczna). HDRP's own quality levels (0 low, 1 medium, 2 high: the pipeline asset's tables) carry the
        /// effects up to Ultra; the maximum steps (Fotorealistyczna) are custom values. The sun's shadow map size goes to
        /// its HDRP data (RenderSettings.sun, DayCycle's).
        /// </summary>
        public static void ApplySettings()
        {
            if (_volume == null)
                return;
            // ambient occlusion: half resolution (normal), full (high), full with twice the steps and a wider reach (maximum)
            Ao.active = Settings.AO > 0;
            Ao.quality.Override(Settings.AO >= 3 ? CustomQuality : Mathf.Clamp(Settings.AO, 0, 2));
            if (Settings.AO >= 3)
            {
                Ao.fullResolution = true;
                Ao.stepCount = 32;
                Ao.maximumRadiusInPixels = 80;
                Ao.bilateralUpsample = true;
                Ao.directionCount = 4;
            }
            else
                Ao.fullResolution = Settings.AO >= 2;
            // screen-space global illumination (the ground's and the leaves' bounced light): "normalne" HDRP's low quality at
            // half resolution, "wysokie" 64 ray steps and the second denoiser pass at half resolution (-1.2 ms on land at
            // 1440p, but the foliage comes out ~4 % flatter in a frozen A/B), "najwyższe" the same at full resolution
            // (Fotorealistyczna's own, as before; FISHSIM_FOTO_SSGI=half gives it "wysokie")
            Ssgi.active = Settings.GI > 0;
            Ssgi.enable.Override(Settings.GI > 0);
            Ssgi.quality.Override(Settings.GI >= 2 ? CustomQuality : 0);
            Ssgi.fullResolutionSS.Override(Settings.GI >= 3);
            if (Settings.GI >= 2)
            {
                Ssgi.maxRaySteps = 64;
                Ssgi.denoiseSS = true;
                Ssgi.halfResolutionDenoiserSS = false;
                Ssgi.denoiserRadiusSS = 0.6f;
                Ssgi.secondDenoiserPassSS = true;
            }
            Bloom.active = Settings.Bloom;
            Bloom.quality.Override(Settings.Quality >= 4 ? 2 : Settings.Quality >= 2 ? 1 : 0);
            Vignette.active = Settings.Vignette;
            // reflections: HDRP's SSR on the opaque surfaces by level (maximum = its own 128 steps); not on the water since
            // 0.22.3: the lake mirrors through its planar probe alone (WaterLook), SSR there lost all that the rod, the line
            // and the hands hid and all that was off screen (the user: holes, steps, the mirror broken under the rod)
            Ssr.active = Settings.Reflections > 0;
            Ssr.enabledTransparent.Override(WaterLook.Legacy);
            Ssr.quality.Override(Settings.Reflections >= 4 ? CustomQuality : Mathf.Clamp(Settings.Reflections - 1, 0, 2));
            if (Settings.Reflections >= 4)
                Ssr.rayMaxIterations = 128;
            // fog: the haze always (Settings.Fog), the volumetric part by its own switch and quality (voxel budget)
            Fog.enabled.Override(Settings.Fog > 0);
            Fog.enableVolumetricFog.Override(Settings.VolumetricFog);
            FitFogGrid();
            // Fotorealistyczna: the Gaussian filter alone (the reprojection of "Both" cost 7-10 ms at 2560x1440 on an RTX 3080;
            // the haze looks the same in stills and in a turning view: Smoke perfhd "compare fog")
            Fog.denoisingMode.Override(Settings.FogQuality == 2 || Settings.FogQuality >= 3 && !FotoFogLight ? FogDenoisingMode.Both : FogDenoisingMode.Gaussian);
            Fog.depthExtent.Override(Settings.FogQuality >= 3 ? 128f : Settings.FogQuality == 2 ? 96f : 64f);
            // volumetric clouds: ray-march steps, light steps, the quality mode and the clouds' shadow on the land
            int c = Mathf.Clamp(Settings.Clouds, 0, 3);
            Clouds.numPrimarySteps.Override(new[] { 32, 48, 64, 128 }[c]);
            Clouds.numLightSteps.Override(new[] { 4, 6, 8, 16 }[c]);
            Clouds.cloudSimpleMode.Override(c >= 2 ? VolumetricClouds.CloudSimpleMode.Quality : VolumetricClouds.CloudSimpleMode.Performance);
            Clouds.shadows.Override(c >= 2);
            Clouds.shadowResolution.Override(c >= 3 ? VolumetricClouds.CloudShadowResolution.High512 : VolumetricClouds.CloudShadowResolution.Medium256);
            // contact shadows: the gaps under the stones, the pier's planks and the hands that the shadow map misses
            Contact.active = Settings.ContactShadows > 0 && Settings.Shadows > 0;
            Contact.quality.Override(Settings.ContactShadows >= 2 ? 2 : 0);
            Contact.length.Override(Settings.ContactShadows >= 2 ? 0.25f : 0.15f);
            Contact.maxDistance.Override(Settings.ContactShadows >= 2 ? 80f : 50f);
            // the sun's shadow map: reach and cascades here, the map's size on the light
            Shadows.maxShadowDistance.Override(Settings.ShadowDistance);
            Shadows.cascadeShadowSplitCount.Override(Settings.ShadowCascades);
            // (HDRP's default splits 5 / 15 / 30 %; the 250 m reach keeps its near cascades as tight: 3.5 / 10 / 28 %)
            bool far = Settings.Shadows >= 5;
            Shadows.cascadeShadowSplit0.Override(far ? 0.035f : 0.05f);
            Shadows.cascadeShadowSplit1.Override(far ? 0.1f : 0.15f);
            Shadows.cascadeShadowSplit2.Override(far ? 0.28f : 0.3f);
            var sun = RenderSettings.sun;
            if (sun != null && Settings.ShadowResolution > 0)
            {
                var hd = Light(sun);
                hd.SetShadowResolutionOverride(true);
                hd.SetShadowResolution(Settings.ShadowResolution);
            }
            // realistic: a gentle contrast; the Nordic grade: more contrast and saturation, teal shadows and warm light
            bool nordic = Settings.Colours == 1;
            Colour.contrast.Override(nordic ? 12f : 5f);
            Colour.saturation.Override(nordic ? 10f : 0f);
            Grade.active = nordic;
            Grade.shadows.Override(new Color(0.35f, 0.55f, 0.6f));
            Grade.highlights.Override(new Color(0.85f, 0.7f, 0.5f));
        }

        /// <summary>The Volume components' "Custom" quality level (their own values instead of the asset's tables).</summary>
        private const int CustomQuality = 3;

        /// <summary>
        /// The upscaler HDRP picks below 100 % (HdrpProject.Pipeline: DLSS, then FSR 2, else TAA Upscale): what the
        /// 3D resolution row names.
        /// </summary>
        public static string Upscaler =>
            HDDynamicResolutionPlatformCapabilities.DLSSDetected ? "DLSS"
            : HDDynamicResolutionPlatformCapabilities.FSR2Detected ? "FSR 2"
            : "TAA Upscale";

        /// <summary>A camera's HDRP data: anti-aliasing from the options, a solid-colour clear where the camera asks for one,
        /// the 3D resolution (dynamic resolution and the upscaler) on the cameras that draw the world to the screen.</summary>
        public static HDAdditionalCameraData Camera(Camera cam)
        {
            Ensure();
            var hd = cam.GetComponent<HDAdditionalCameraData>() ?? cam.gameObject.AddComponent<HDAdditionalCameraData>();
            hd.antialiasing = Settings.AntiAliasing switch
            {
                0 => HDAdditionalCameraData.AntialiasingMode.None,
                1 => HDAdditionalCameraData.AntialiasingMode.FastApproximateAntialiasing,
                2 => HDAdditionalCameraData.AntialiasingMode.SubpixelMorphologicalAntiAliasing,
                _ => HDAdditionalCameraData.AntialiasingMode.TemporalAntialiasing,
            };
            hd.TAAQuality = Settings.Quality >= 4 ? HDAdditionalCameraData.TAAQualityLevel.High : HDAdditionalCameraData.TAAQualityLevel.Medium;
            hd.SMAAQuality = Settings.Quality >= 3 ? HDAdditionalCameraData.SMAAQualityLevel.High : HDAdditionalCameraData.SMAAQualityLevel.Medium;
            hd.taaSharpenStrength = Settings.Sharpen ? 0.6f : 0.3f;
            // below 100 %: HDRP renders smaller and the upscaler (DLSS / FSR 2 / TAAU) brings it up (the percentage comes
            // from the scaler set in Ensure); only the world's cameras on the screen, not the studios' textures
            bool world = cam.targetTexture == null && cam.cullingMask != 0;
            // the close trees' mirror copies are drawn only by the lake's mirror (Forest.MirrorOnlyLayer)
            if (cam.cullingMask != 0 && cam.cullingMask != 1 << StudioLayer)
                cam.cullingMask &= ~(1 << Forest.MirrorOnlyLayer);
            hd.allowDynamicResolution = world && Settings.RenderPercent < 100f;
            // the hair's dithered edges want a resolve over frames (FSCharacter.hlsl)
            if (world)
                Shader.SetGlobalFloat("_FSTemporalAA", hd.antialiasing == HDAdditionalCameraData.AntialiasingMode.TemporalAntialiasing || hd.allowDynamicResolution ? 1f : 0f);
            hd.allowDeepLearningSuperSampling = true;
            hd.allowFidelityFX2SuperResolution = true;
            hd.deepLearningSuperSamplingUseCustomQualitySettings = true;
            // NVIDIA.DLSSQuality: 0 performance, 1 balanced, 2 quality, 3 ultra performance (the network's preset; the
            // resolution itself is the 3D resolution option)
            float pct = Settings.RenderPercent;
            hd.deepLearningSuperSamplingQuality = pct >= 66f ? 2u : pct >= 57f ? 1u : pct >= 49f ? 0u : 3u;
            hd.fidelityFX2SuperResolutionUseCustomAttributes = true;
            hd.fidelityFX2SuperResolutionUseOptimalSettings = false;
            hd.fidelityFX2SuperResolutionEnableSharpening = Settings.Sharpen;
            hd.fidelityFX2SuperResolutionSharpening = 0.5f;
            // no shadows at all: the shadow maps are not drawn (HDRP's frame settings; the sun keeps its shadow switch)
            bool noShadows = Settings.Shadows == 0 && world;
            var mask = hd.renderingPathCustomFrameSettingsOverrideMask;
            mask.mask[(uint)FrameSettingsField.ShadowMaps] = noShadows;
            hd.renderingPathCustomFrameSettingsOverrideMask = mask;
            hd.renderingPathCustomFrameSettings.SetEnabled(FrameSettingsField.ShadowMaps, !noShadows);
            hd.customRenderingSettings = noShadows || mask.mask[(uint)FrameSettingsField.Postprocess];
            if (cam.clearFlags == CameraClearFlags.SolidColor)
            {
                hd.clearColorMode = HDAdditionalCameraData.ClearColorMode.Color;
                hd.backgroundColorHDR = cam.backgroundColor.linear;
            }
            return hd;
        }

        /// <summary>A light's HDRP data (made at run time a light has none).</summary>
        public static HDAdditionalLightData Light(Light l)
        {
            return l.GetComponent<HDAdditionalLightData>() ?? l.gameObject.AddComponent<HDAdditionalLightData>();
        }

        /// <summary>A lamp, campfire or window light: physical units, the Built-in intensity scaled.</summary>
        public static void Lamp(Light l)
        {
            Light(l);
            l.lightUnit = LightUnit.Lumen;
        }

        public static float Lumen(float builtIn) => builtIn * LumenPerUnit;

        /// <summary>Lux per unit of a Built-in directional light that lights the world beside the sun (the arms' fill).</summary>
        public const float LuxPerUnit = SunLux / 1.9f;

        /// <summary>The GameObject layer of the studio scenes (tackle preview, smoke studios) and the rendering-layer
        /// bits that keep their lights (and the arms' fill) off the world: HDRP has no light culling mask.</summary>
        public const int StudioLayer = 30, StudioBit = 6, ArmsBit = 7;

        /// <summary>Lux of a studio light per Built-in unit: the studio's exposure is fixed at EV 0 (x 1/1.2) and a
        /// Lambert surface returns E/pi, so pi x 1.2 keeps the Built-in brightness.</summary>
        public const float StudioLuxPerUnit = Mathf.PI * 1.2f;

        private static Volume? _studio;

        /// <summary>A light that lights only the renderers carrying <paramref name="bit"/> in their rendering layers.</summary>
        public static void LightOnly(Light l, int bit, float lux)
        {
            var hd = Light(l);
            l.lightUnit = LightUnit.Lux;
            l.intensity = lux;
            hd.lightlayersMask = (UnityEngine.Rendering.HighDefinition.RenderingLayerMask)(1u << bit);
        }

        /// <summary>
        /// A studio camera (renders <see cref="StudioLayer"/> into a texture): it sees only the studio's Volume (fixed
        /// exposure, no tone mapping, a soft grey gradient sky for the ambient light, no fog or clouds), and its
        /// directional lights light only the studio's renderers (<see cref="StudioRender"/> marks them).
        /// </summary>
        public static void Studio(Camera cam, params Light[] lights)
        {
            var hd = Camera(cam);
            hd.volumeLayerMask = 1 << StudioLayer;
            hd.antialiasing = HDAdditionalCameraData.AntialiasingMode.SubpixelMorphologicalAntiAliasing;
            if (cam.targetTexture != null && cam.targetTexture.antiAliasing > 1)
                cam.targetTexture.antiAliasing = 1;
            if (_studio == null)
            {
                var go = new GameObject("HDRP Studio look") { layer = StudioLayer };
                Object.DontDestroyOnLoad(go);
                _studio = go.AddComponent<Volume>();
                _studio.isGlobal = true;
                var p = ScriptableObject.CreateInstance<VolumeProfile>();
                p.name = "Studio look";
                _studio.sharedProfile = p;
                var env = p.Add<VisualEnvironment>(true);
                env.skyType.Override((int)SkyType.Gradient);
                env.skyAmbientMode.Override(SkyAmbientMode.Dynamic);
                var sky = p.Add<GradientSky>(true);
                sky.top.Override(new Color(0.36f, 0.4f, 0.45f));
                sky.middle.Override(new Color(0.3f, 0.31f, 0.32f));
                sky.bottom.Override(new Color(0.16f, 0.15f, 0.14f));
                var exp = p.Add<Exposure>(true);
                exp.mode.Override(ExposureMode.Fixed);
                exp.fixedExposure.Override(0f);
                p.Add<Tonemapping>(true).mode.Override(TonemappingMode.None);
                p.Add<Fog>(true).enabled.Override(false);
                p.Add<VolumetricClouds>(true).enable.Override(false);
                p.Add<Bloom>(true).intensity.Override(0f);
                p.Add<Vignette>(true).intensity.Override(0f);
                p.Add<ContactShadows>(true).enable.Override(false);
                p.Add<ScreenSpaceAmbientOcclusion>(true).intensity.Override(0f);
                // HDRP's default profile blurs motion (intensity 0.5) and adds screen-space effects: a studio camera
                // jumps between shots, so its first frame at a new place smeared the model along the jump
                p.Add<MotionBlur>(true).intensity.Override(0f);
                p.Add<ScreenSpaceReflection>(true).enabled.Override(false);
                p.Add<GlobalIllumination>(true).enable.Override(false);
                p.Add<DepthOfField>(true).focusMode.Override(DepthOfFieldMode.Off);
                p.Add<ChromaticAberration>(true).intensity.Override(0f);
                p.Add<FilmGrain>(true).intensity.Override(0f);
                p.Add<LensDistortion>(true).intensity.Override(0f);
            }
            if (lights.Length == 0)
            {
                // the smoke studios' directional lights, made just before (their Built-in culling mask names the layer)
                var found = new System.Collections.Generic.List<Light>();
                foreach (var l in Object.FindObjectsByType<Light>(FindObjectsSortMode.None))
                    if (l.type == LightType.Directional && l.cullingMask == 1 << StudioLayer && StudioLights.Add(l))
                        found.Add(l);
                lights = found.ToArray();
            }
            foreach (var l in lights)
            {
                StudioLights.Add(l);
                LightOnly(l, StudioBit, l.intensity * StudioLuxPerUnit);
                // off outside the studio's own renders (StudioRender): the instanced forest and the ground took the
                // studio's warm key despite the light layers, so after the inventory the night looked like a sunny day
                l.enabled = false;
            }
        }

        private static readonly System.Collections.Generic.HashSet<Light> StudioLights = new();

        /// <summary>Marks the studio layer's renderers for the studio lights (only those) and renders the camera.</summary>
        public static void StudioRender(Camera cam)
        {
            foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                if (r.gameObject.layer == StudioLayer)
                    r.renderingLayerMask = 1u << StudioBit;
            StudioLights.RemoveWhere(l => l == null);
            foreach (var l in StudioLights)
                l.enabled = true;
            try
            {
                cam.Render();
            }
            finally
            {
                foreach (var l in StudioLights)
                    l.enabled = false;
            }
        }

        /// <summary>
        /// A material made at run time from one of the game's Shader Graphs, made ready for HDRP: its _Cull (0 = both
        /// faces) becomes HDRP's double-sidedness (the characters' and buildings' back faces flip their normals, the
        /// other shaders light both faces alike), then HDRP sets the keywords, passes and render queue it needs. Call it
        /// after the material's properties are set (again when _Cull changes).
        /// </summary>
        public static Material Ready(Material m)
        {
            if (m.HasProperty("_Cull") && m.HasProperty("_DoubleSidedEnable"))
            {
                bool two = m.GetFloat("_Cull") < 0.5f;
                m.SetFloat("_DoubleSidedEnable", two ? 1f : 0f);
                string shader = m.shader.name;
                m.SetFloat("_DoubleSidedNormalMode", shader is "FS/LitTex" or "FS/Weathered" ? 0f : 2f);   // 0 flip, 2 none
            }
            HDMaterial.ValidateMaterial(m);
            return m;
        }
    }
}

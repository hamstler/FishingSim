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

        private static Volume? _volume;

        public static VisualEnvironment Environment { get; private set; } = null!;
        public static PhysicallyBasedSky Sky { get; private set; } = null!;
        public static VolumetricClouds Clouds { get; private set; } = null!;
        public static Fog Fog { get; private set; } = null!;
        public static Exposure Exposure { get; private set; } = null!;
        public static Bloom Bloom { get; private set; } = null!;
        public static Vignette Vignette { get; private set; } = null!;
        public static ScreenSpaceAmbientOcclusion Ao { get; private set; } = null!;
        public static ScreenSpaceReflection Ssr { get; private set; } = null!;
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
            Contact = p.Add<ContactShadows>(true);
            Contact.enable.Override(true);
            Shadows = p.Add<HDShadowSettings>(true);
            Shadows.maxShadowDistance.Override(110f);
            Colour = p.Add<ColorAdjustments>(true);
            Grade = p.Add<SplitToning>(true);
            ApplySettings();
            SnapExposure();
            return _volume;
        }

        private static int _snapFrames;

        /// <summary>
        /// The exposure jumps to the scene's at once for a few frames (a new map, a skip of the clock, a cut to another
        /// place): HDRP's eye adaptation otherwise takes seconds to come out of a bright noon into the night.
        /// </summary>
        public static void SnapExposure(int frames = 4)
        {
            if (_volume == null)
                return;
            Exposure.adaptationMode.Override(AdaptationMode.Fixed);
            _snapFrames = Mathf.Max(_snapFrames, frames);
        }

        /// <summary>Once a frame (DayCycle): back to the eye's gradual adaptation after a snap.</summary>
        public static void Tick()
        {
            if (_snapFrames > 0 && --_snapFrames == 0)
                Exposure.adaptationMode.Override(AdaptationMode.Progressive);
        }

        /// <summary>The graphics options (Settings) onto the Volume.</summary>
        public static void ApplySettings()
        {
            if (_volume == null)
                return;
            Ao.active = Settings.AO > 0;
            Ao.fullResolution = Settings.AO >= 2;
            Bloom.active = Settings.Bloom;
            Vignette.active = Settings.Vignette;
            Ssr.active = Settings.Reflections > 0;
            Fog.enabled.Override(Settings.Fog > 0);
            Fog.enableVolumetricFog.Override(Settings.VolumetricFog);
            Contact.active = Settings.Shadows >= 3;
            Shadows.maxShadowDistance.Override(Settings.Shadows switch { 0 => 0f, 1 => 40f, 2 => 70f, 3 => 110f, _ => 160f });
            Shadows.cascadeShadowSplitCount.Override(Settings.Shadows >= 3 ? 4 : Settings.Shadows == 2 ? 2 : 1);
            // realistic: a gentle contrast; the Nordic grade: more contrast and saturation, teal shadows and warm light
            bool nordic = Settings.Colours == 1;
            Colour.contrast.Override(nordic ? 12f : 5f);
            Colour.saturation.Override(nordic ? 10f : 0f);
            Grade.active = nordic;
            Grade.shadows.Override(new Color(0.35f, 0.55f, 0.6f));
            Grade.highlights.Override(new Color(0.85f, 0.7f, 0.5f));
        }

        /// <summary>A camera's HDRP data: anti-aliasing from the options, a solid-colour clear where the camera asks for one.</summary>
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
            hd.taaSharpenStrength = Settings.Sharpen ? 0.6f : 0.3f;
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
            }
        }

        private static readonly System.Collections.Generic.HashSet<Light> StudioLights = new();

        /// <summary>Marks the studio layer's renderers for the studio lights (only those) and renders the camera.</summary>
        public static void StudioRender(Camera cam)
        {
            foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                if (r.gameObject.layer == StudioLayer)
                    r.renderingLayerMask = 1u << StudioBit;
            cam.Render();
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

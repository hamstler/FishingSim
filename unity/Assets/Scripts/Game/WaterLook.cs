using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Game
{
    /// <summary>
    /// The lake's HDRP extras round the game's own water (docs/GraphicsOverhaul, stage 3; the surface and its waves stay
    /// Waves.cs + FSWater.hlsl, so the float, the boat and the line ride exactly what is drawn):
    /// <list type="bullet">
    /// <item>a planar reflection probe on the water's rest plane following the camera, so the far shores, the hills, the
    /// clouds and the pier stand mirrored in the lake (SSR alone lost everything off screen and HDRP's sky probe has no
    /// land in it: the far water was a flat grey sheen); its resolution follows the Reflections setting (off at 0);</item>
    /// <item>the underwater view: while the camera is below the surface (Waves.HeightAt) a custom pass absorbs and tints
    /// everything by the distance through the water (the map's colour and clarity, the murk), and the water's back faces
    /// show the Snell window;</item>
    /// <item>the murk (DayCycle.Murk, Core/Methods/Turbidity: rain's silt) on the water material and the fish's
    /// visibility.</item>
    /// </list>
    /// </summary>
    public sealed class WaterLook : MonoBehaviour
    {
        /// <summary>Unity's built-in "Water" layer: the surface, left out of its own reflection.</summary>
        public const int WaterLayer = 4;

        public DayCycle? Day { get; set; }
        public Swimmers? Swimmers { get; set; }
        /// <summary>The map (where its lake goes on past the water mesh's grid: <see cref="BuildWaterBoxes"/>).</summary>
        public Lake? Lake { get; set; }

        /// <summary>
        /// Smoke (perfhd A/B): the mirror drawn every frame even with no water in view, as in 0.22.3 (the land view on
        /// High paid ~5 ms of GPU for a reflection nobody saw).
        /// </summary>
        internal static bool MirrorAlways = Environment.GetEnvironmentVariable("FISHSIM_MIRROR_ALWAYS") == "1";

        /// <summary>Whether the mirror is being drawn this frame (some water in the player's view).</summary>
        public bool MirrorLive => _mirrorLive;

        // the water's parts as boxes: the mesh's grid cells near the lake and, on the flat ring round it, the tiles where
        // the lake goes on past the map's edge (elsewhere the ring lies under the land)
        private readonly List<Bounds> _waterBoxes = new();
        private readonly Plane[] _planes = new Plane[6];
        private bool _mirrorLive = true;

        /// <summary>True while the camera is under the water (for screenshots and tests).</summary>
        public bool Underwater { get; private set; }

        private Material? _water;
        private float _clarity = 3f;
        private PlanarReflectionProbe? _probe;
        private int _probeRes = -1;
        private CustomPassVolume? _volume;
        private UnderwaterPass? _pass;
        private Volume? _underLight;
        private float _appliedMurk = -1f;

        private static readonly int MurkId = Shader.PropertyToID("_Murk");

        /// <summary>The map's water: its material and clarity (LocationData.WaterClarity).</summary>
        public void Attach(Material water, GameObject surface, float clarity)
        {
            _water = water;
            _clarity = clarity;
            surface.layer = WaterLayer;
            _appliedMurk = -1f;
            BuildWaterBoxes(surface);
            _mirrorLive = true;
            EnsureProbe();
            EnsurePass();
        }

        /// <summary>
        /// Smoke: the look before the water fixes of 0.22.3 (the before/after shots): the mirror only from High (512),
        /// no horizon crowns in it, HDRP's SSR on the water (HdLook) and the waves inside the boats (WaterExcluder).
        /// </summary>
        public static bool Legacy;

        /// <summary>The mirror's resolution by the Reflections setting (0 = none, the sky only).</summary>
        public static int MirrorResolution(int reflections) => Legacy
            ? reflections switch { <= 1 => 0, 2 => 512, 3 => 1024, _ => 2048 }
            : reflections switch { <= 0 => 0, 1 or 2 => 512, 3 => 1024, _ => 2048 };

        /// <summary>The mirror is redrawn every <see cref="MirrorInterval"/>-th frame (Low: every other one, half the cost).</summary>
        public static int MirrorInterval => !Legacy && Settings.Reflections == 1 ? 2 : 1;

        /// <summary>The far forest's crowns (Forest.HorizonLayer) stand in the mirror at Maximum only (on High they cost
        /// ~4 ms of GPU on an RTX 3080: Smoke "waterfix perf").</summary>
        public static bool MirrorHorizon => !Legacy && Settings.Reflections >= 4;

        private int _probeInterval = -1;
        private bool _probeHorizon;
        private int _probeFrame;

        private void EnsureProbe()
        {
            // the lake's reflections are this mirror alone (since 0.22.3; HDRP's SSR on the water lost everything behind
            // the rod, the line and the hands and everything off screen: the user's holes, steps and the mirror broken
            // under the rod): Low 512 redrawn every other frame, Medium 512, High 1024, Maximum 2048 with the far
            // forest's crowns; the ripples blur it anyway (the cost: Smoke "waterfix perf" and "vram" lines)
            int res = MirrorResolution(Settings.Reflections);
            int interval = MirrorInterval;
            bool horizon = MirrorHorizon;
            if (res == _probeRes && interval == _probeInterval && horizon == _probeHorizon && (_probe != null || res == 0))
                return;
            _probeRes = res;
            _probeInterval = interval;
            _probeHorizon = horizon;
            if (res == 0)
            {
                if (_probe != null)
                    _probe.gameObject.SetActive(false);
                return;
            }
            if (_probe == null)
            {
                var go = new GameObject("WaterReflection");
                go.transform.SetParent(transform, false);
                // added to an active object: on an inactive one its Awake (HDRP's settings migration) runs only at the
                // activation and resets every setting made here (the probe stayed a baked one and never rendered)
                _probe = go.AddComponent<PlanarReflectionProbe>();
                _probe.mode = ProbeSettings.Mode.Realtime;
                // only the water's band uses it: the beach and the pier's deck keep the ordinary probes
                _probe.influenceVolume.shape = InfluenceShape.Box;
                _probe.influenceVolume.boxSize = new Vector3(4000f, 1.4f, 4000f);
                _probe.influenceVolume.boxBlendDistancePositive = new Vector3(0f, 0.25f, 0f);
                _probe.influenceVolume.boxBlendDistanceNegative = new Vector3(0f, 0.25f, 0f);
                ref var s = ref _probe.settingsRaw;
                // the far hills and the backdrop stand kilometres away (the default 1 km cut them off)
                s.cameraSettings.frustum.farClipPlaneRaw = Backdrop.Reach;
                s.cameraSettings.customRenderingSettings = true;
                // the mirrored view is a second render of the scene (~2 ms of GPU on an RTX 3080 at 1080p): without the
                // screen-space extras and the sun's shadow maps (the ripples blur them away), at a coarser level of detail
                foreach (var f in new[] { FrameSettingsField.SSAO, FrameSettingsField.SSR, FrameSettingsField.TransparentSSR,
                             FrameSettingsField.SSGI, FrameSettingsField.ContactShadows, FrameSettingsField.MotionVectors,
                             FrameSettingsField.Decals, FrameSettingsField.ScreenSpaceShadows, FrameSettingsField.ShadowMaps })
                {
                    _probe.frameSettingsOverrideMask.mask[(uint)f] = true;
                    _probe.frameSettings.SetEnabled(f, false);
                }
                _probe.frameSettingsOverrideMask.mask[(uint)FrameSettingsField.LODBiasMode] = true;
                _probe.frameSettingsOverrideMask.mask[(uint)FrameSettingsField.LODBias] = true;
                _probe.frameSettings.lodBiasMode = LODBiasMode.ScaleQualitySettings;
                _probe.frameSettings.lodBias = 0.5f;
            }
            ref var rs = ref _probe.settingsRaw;
            // the first-person rod and hands are drawn only in the player's camera (AnglerMotion: the mirror sees the
            // world's body with its own rod, as the water would show the angler); the arms' layer is never in it
            rs.cameraSettings.culling.cullingMask = ~((1 << WaterLayer) | (1 << 29) | (1 << HdLook.StudioLayer) | (horizon ? 0 : 1 << Forest.HorizonLayer));
            // a little wider than the view: the waves tip the reflected rays past the frame's edges (they fell back to the
            // sky there)
            rs.frustum.fieldOfViewMode = ProbeSettings.Frustum.FOVMode.Viewer;
            rs.frustum.viewerScale = Legacy ? 1f : 1.15f;
            _probe.realtimeMode = interval > 1 ? ProbeSettings.RealtimeMode.OnDemand : ProbeSettings.RealtimeMode.EveryFrame;
            _mirrorLive = true;
            rs.resolutionScalable.useOverride = true;
            rs.resolutionScalable.@override = res switch
            {
                512 => PlanarReflectionAtlasResolution.Resolution512,
                1024 => PlanarReflectionAtlasResolution.Resolution1024,
                _ => PlanarReflectionAtlasResolution.Resolution2048,
            };
            _probe.gameObject.SetActive(true);
            if (interval > 1)
                _probe.RequestRenderNextUpdate();
        }

        /// <summary>
        /// The water surface's mesh as boxes for the view test: its grid triangles over water gathered per 8 m cell, its ring's big
        /// quads cut into 256 m tiles of which only those over the lake (Lake.InsideMetres, 5x5 samples) are kept.
        /// </summary>
        private void BuildWaterBoxes(GameObject surface)
        {
            _waterBoxes.Clear();
            if (!surface.TryGetComponent<MeshFilter>(out var mf) || mf.sharedMesh == null || !mf.sharedMesh.isReadable)
                return;
            // 8 m cells of triangles over real water (the mesh runs 2 m and more under the bank to hide the shore's
            // wobble: those parts never show), as high as the waves stand (the camera on the pier looking inland has the
            // bank a few metres ahead below the picture: a box up to eye height would keep the mirror on there)
            const float cell = 8f, tile = 256f, low = -1f, high = 1f;
            var mesh = mf.sharedMesh;
            var verts = mesh.vertices;
            var tris = mesh.triangles;
            var tr = surface.transform;
            var cells = new Dictionary<(int, int), Bounds>();
            int ringTiles = 0;
            for (int t = 0; t + 2 < tris.Length; t += 3)
            {
                Vector3 a = tr.TransformPoint(verts[tris[t]]), b = tr.TransformPoint(verts[tris[t + 1]]), c = tr.TransformPoint(verts[tris[t + 2]]);
                float x0 = Mathf.Min(a.x, Mathf.Min(b.x, c.x)), x1 = Mathf.Max(a.x, Mathf.Max(b.x, c.x));
                float z0 = Mathf.Min(a.z, Mathf.Min(b.z, c.z)), z1 = Mathf.Max(a.z, Mathf.Max(b.z, c.z));
                if (x1 - x0 > 200f || z1 - z0 > 200f)
                {
                    // a ring quad (two triangles each: the tiles are tested against the triangle's own box, so each tile
                    // may come twice; harmless)
                    for (float tx = x0; tx < x1; tx += tile)
                        for (float tz = z0; tz < z1; tz += tile)
                        {
                            float ex = Mathf.Min(tx + tile, x1), ez = Mathf.Min(tz + tile, z1);
                            bool water = Lake == null;
                            for (int i = 0; i < 5 && !water; i++)
                                for (int j = 0; j < 5 && !water; j++)
                                    water = Lake!.InsideMetres(Mathf.Lerp(tx, ex, i / 4f), Mathf.Lerp(tz, ez, j / 4f)) > -30f;
                            if (!water)
                                continue;
                            var box = new Bounds();
                            box.SetMinMax(new Vector3(tx, low, tz), new Vector3(ex, high, ez));
                            _waterBoxes.Add(box);
                            ringTiles++;
                        }
                    continue;
                }
                if (Lake != null && Lake.InsideMetres((a.x + b.x + c.x) / 3f, (a.z + b.z + c.z) / 3f) < -1f)
                    continue;
                var key = (Mathf.FloorToInt((x0 + x1) * 0.5f / cell), Mathf.FloorToInt((z0 + z1) * 0.5f / cell));
                var tb = new Bounds();
                tb.SetMinMax(new Vector3(x0, low, z0), new Vector3(x1, high, z1));
                if (cells.TryGetValue(key, out var have))
                {
                    have.Encapsulate(tb);
                    cells[key] = have;
                }
                else
                    cells[key] = tb;
            }
            _waterBoxes.AddRange(cells.Values);
            Debug.Log($"WATER view boxes: {cells.Count} grid cells, {ringTiles} ring tiles over the lake");
        }

        /// <summary>Whether any of the water's boxes stands in the camera's view (the mirror is needed this frame).</summary>
        private bool WaterInView(Camera cam)
        {
            if (_waterBoxes.Count == 0)
                return true;
            GeometryUtility.CalculateFrustumPlanes(cam, _planes);
            foreach (var b in _waterBoxes)
                if (GeometryUtility.TestPlanesAABB(_planes, b))
                    return true;
            return false;
        }

        /// <summary>The mirror's state for the smoke log.</summary>
        public string ProbeState()
        {
            if (_probe == null)
                return $"no probe (reflections {Settings.Reflections})";
            var t = _probe.realtimeTexture;
            return $"probe active {_probe.isActiveAndEnabled}, res {_probeRes}, every {_probeInterval} frame(s), horizon {_probeHorizon}, legacy {Legacy}, texture {(t != null ? t.width + "x" + t.height : "none")}, " +
                   $"far {_probe.settingsRaw.cameraSettings.frustum.farClipPlaneRaw:0}, at {_probe.transform.position}";
        }

        private void EnsurePass()
        {
            if (_volume != null)
                return;
            var shader = Shader.Find("Hidden/FS/Underwater");
            if (shader == null)
            {
                Debug.LogWarning("WaterLook: Hidden/FS/Underwater missing, no underwater view");
                return;
            }
            var go = new GameObject("Underwater");
            go.transform.SetParent(transform, false);
            _volume = go.AddComponent<CustomPassVolume>();
            _volume.isGlobal = true;
            _volume.injectionPoint = CustomPassInjectionPoint.BeforePostProcess;
            _pass = (UnderwaterPass)_volume.AddPassOfType(typeof(UnderwaterPass));
            _pass.name = "Underwater";
            _pass.Material = new Material(shader) { name = "Underwater" };
            _pass.enabled = false;

            // under the water nothing mirrors the sky: between water and a wet bait, a fish or a stone the reflectance is
            // ((1.4 - 1.33) / 2.73)^2, under a thousandth, and the sky shows only through the Snell window, so the probes'
            // and the sky's reflections are all but taken away while the eye is below (smooth baits, rosówka 0.12,
            // corn 0.15, maggots 0.31 rough, mirrored the bright sky and the dark scene's exposure blew them out white)
            var lightGo = new GameObject("UnderwaterLight");
            lightGo.transform.SetParent(transform, false);
            _underLight = lightGo.AddComponent<Volume>();
            _underLight.isGlobal = true;
            _underLight.priority = 50f;
            _underLight.weight = 0f;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            profile.name = "Underwater light";
            profile.Add<IndirectLightingController>(true).reflectionLightingMultiplier.Override(0.05f);
            _underLight.sharedProfile = profile;
        }

        private void OnEnable() => Settings.Changed += EnsureProbe;
        private void OnDisable() => Settings.Changed -= EnsureProbe;

        private void LateUpdate()
        {
            var cam = Camera.main;
            if (cam == null || _water == null)
                return;
            var at = cam.transform.position;
            float murk = Day != null ? Day.Murk : 0f;
            if (Mathf.Abs(murk - _appliedMurk) > 0.01f)
            {
                _water.SetFloat(MurkId, murk);
                if (Swimmers != null)
                    Swimmers.Clarity = _clarity * Core.Methods.Turbidity.ClarityFactor(murk);
                _appliedMurk = murk;
            }
            // the mirror plane is the water's rest level under the camera (it slides along, the plane stays)
            if (_probe != null && _probe.gameObject.activeSelf)
            {
                _probe.transform.SetPositionAndRotation(new Vector3(at.x, 0f, at.z), Quaternion.identity);
                // the mirror is drawn only while some water is in the player's view (looking inland it is a second render
                // of the whole scene that no pixel shows); the frame the water comes into view it is drawn again before
                // that frame's picture (this runs in LateUpdate, before the cameras render)
                bool live = MirrorAlways || WaterInView(cam);
                if (_probeInterval > 1)
                {
                    if (live && (++_probeFrame % _probeInterval == 0 || !_mirrorLive))
                        _probe.RequestRenderNextUpdate();
                }
                else if (live != _mirrorLive)
                {
                    _probe.realtimeMode = live ? ProbeSettings.RealtimeMode.EveryFrame : ProbeSettings.RealtimeMode.OnDemand;
                    if (live)
                        _probe.RequestRenderNextUpdate();
                }
                _mirrorLive = live;
            }

            var site = Waves.SiteAt(at.x, at.z);
            bool under = site.x > 0.05f && at.y < Waves.HeightAt(at.x, at.z) - 0.03f;
            Underwater = under;
            if (_probe != null && _probe.gameObject.activeSelf == under && _probeRes > 0)
                _probe.gameObject.SetActive(!under);     // under the water the mirror is useless
            if (_pass == null)
                return;
            _pass.enabled = under;
            if (_underLight != null)
                _underLight.weight = under ? 1f : 0f;
            if (!under)
                return;
            var shallow = _water.GetColor("_Shallow").linear;
            var deep = _water.GetColor("_Deep").linear;
            var body = Color.Lerp(shallow, deep, 0.5f);
            var tint = (Vector4)_water.GetVector("_Extinction");
            var ext = new Vector3(tint.x, tint.y, tint.z) * (1.4f / Mathf.Max(_clarity, 0.3f));
            float m = Mathf.Clamp01(murk);
            ext *= 1f / (1f - 0.55f * m);
            ext = Vector3.Scale(ext, Vector3.Lerp(Vector3.one, new Vector3(1.15f, 1f, 1.45f), m));
            body = Color.Lerp(body, new Color(0.075f, 0.068f, 0.04f), m * 0.75f);
            float top = Mathf.Max(body.maxColorComponent, 1e-3f);
            var mat = _pass.Material!;
            mat.SetVector("_UWBody", new Vector4(body.r / top, body.g / top, body.b / top, 1f));
            mat.SetVector("_UWExtinction", new Vector4(ext.x, ext.y, ext.z, 0f));
            mat.SetVector("_UWParams", new Vector4(at.y, Waves.HeightAt(at.x, at.z), Shader.GetGlobalFloat("_Daylight"), Waves.Time));
            // the scattered light in the sun's units (a white surface under one Built-in sun unit is LuxPerUnit / pi
            // cd/m2), the night's floor in the moon's
            mat.SetVector("_UWLight", new Vector4(HdLook.LuxPerUnit / Mathf.PI, 4f * HdLook.MoonLuxPerUnit / Mathf.PI, 0f, 0f));
        }

        private void OnDestroy()
        {
            if (_pass?.Material != null)
                Destroy(_pass.Material);
            if (_underLight != null && _underLight.sharedProfile != null)
                Destroy(_underLight.sharedProfile);
        }

        /// <summary>
        /// The underwater pass: copies the camera's colour (everything drawn, the water's back faces too) and draws the
        /// absorption over it (Resources/Shaders/Underwater.shader).
        /// </summary>
        [System.Serializable]
        public sealed class UnderwaterPass : CustomPass
        {
            public Material? Material;
            private RTHandle? _copy;
            private static readonly int SourceId = Shader.PropertyToID("_UWSource");

            protected override void Setup(ScriptableRenderContext renderContext, CommandBuffer cmd)
            {
                _copy = RTHandles.Alloc(Vector2.one, TextureXR.slices, dimension: TextureXR.dimension,
                    colorFormat: GraphicsFormat.R16G16B16A16_SFloat, useDynamicScale: true, name: "UnderwaterCopy");
            }

            protected override void Execute(CustomPassContext ctx)
            {
                if (Material == null || _copy == null)
                    return;
                CustomPassUtils.Copy(ctx, ctx.cameraColorBuffer, _copy);
                ctx.propertyBlock.SetTexture(SourceId, _copy);
                CoreUtils.DrawFullScreen(ctx.cmd, Material, ctx.cameraColorBuffer, ctx.propertyBlock, 0);
            }

            protected override void Cleanup()
            {
                _copy?.Release();
                _copy = null;
            }
        }
    }
}

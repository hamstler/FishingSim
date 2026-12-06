using UnityEngine;
using UnityEngine.Rendering;

namespace FishingSim.Game
{
    /// <summary>
    /// The sky the lake reflects: the live skybox (FS/Sky: scattering, sunset glow, clouds, stars) rendered into a small
    /// HDR cubemap with mips (the water reads blurrier mips in the wind). All six faces in one frame (six sky draws of
    /// 256 px, a fraction of a millisecond): rolled one face a frame, a jump in the time of day (a night's sleep, the
    /// smoke test's 10:00 -> 17:20) left faces of the old sky, white noon patches on the evening water. Captured every
    /// Interval seconds and at once when the sun has moved. The sun's disk is left out (Sky.shader's _SkyNoDisk): the
    /// water draws its own glint, and a disk a texel wide would sparkle. Only the water reads it (_WaterSkyCube), so
    /// nothing else's reflections change.
    /// </summary>
    public sealed class WaterSky : MonoBehaviour
    {
        private static readonly int CubeId = Shader.PropertyToID("_WaterSkyCube");
        private static readonly int OnId = Shader.PropertyToID("_WaterSkyOn");
        private static readonly int NoDiskId = Shader.PropertyToID("_SkyNoDisk");
        private static readonly int SunId = Shader.PropertyToID("_SunDirection");
        private static readonly int DebugId = Shader.PropertyToID("_WaterDebug");

        /// <summary>Seconds between two captures (the sky changes slowly; the clouds drift).</summary>
        public float Interval = 0.5f;

        private RenderTexture? _cube;
        private Camera? _cam;
        private float _next;
        private Vector3 _sun;

        // FISHSIM_WATER_DEBUG=1..7 holds Water.shader's debug view in every shot (1 thickness, 2 refraction, 3 Fresnel,
        // 4 scene depth, 5 reflection, 6 SSR hit / far weight / Fresnel, 7 mirrored sky)
        private readonly float _debug = float.TryParse(System.Environment.GetEnvironmentVariable("FISHSIM_WATER_DEBUG"), out float d) ? d : 0f;

        private void Start()
        {
            if (SystemInfo.graphicsDeviceType == GraphicsDeviceType.Null)
            {
                enabled = false;
                return;
            }
            _cube = new RenderTexture(256, 256, 16, RenderTextureFormat.DefaultHDR)
            {
                name = "WaterSkyCube",
                dimension = TextureDimension.Cube,
                useMipMap = true,
                autoGenerateMips = false,
                filterMode = FilterMode.Trilinear,
                wrapMode = TextureWrapMode.Clamp,
            };
            _cube.Create();
            var go = new GameObject("WaterSkyCamera");
            go.transform.SetParent(transform, false);
            _cam = go.AddComponent<Camera>();
            _cam.enabled = false;
            _cam.cullingMask = 0;
            _cam.clearFlags = CameraClearFlags.Skybox;
            _cam.allowHDR = true;
            _cam.allowMSAA = false;
            _cam.nearClipPlane = 0.1f;
            _cam.farClipPlane = 10f;
            Shader.SetGlobalTexture(CubeId, _cube);
        }

        private void LateUpdate()
        {
            if (_debug > 0f)
                Shader.SetGlobalFloat(DebugId, _debug);
            if (_cam == null || _cube == null)
                return;
            var sun = (Vector3)Shader.GetGlobalVector(SunId);
            if (Time.unscaledTime < _next && (sun - _sun).sqrMagnitude < 1e-4f)
                return;
            _sun = sun;
            _next = Time.unscaledTime + Interval;
            Shader.SetGlobalFloat(NoDiskId, 1f);
            _cam.RenderToCubemap(_cube, 63);
            Shader.SetGlobalFloat(NoDiskId, 0f);
            _cube.GenerateMips();
            Shader.SetGlobalFloat(OnId, 1f);
        }

        private void OnDestroy()
        {
            Shader.SetGlobalFloat(OnId, 0f);
            if (_cam != null)
                Destroy(_cam.gameObject);
            if (_cube != null)
            {
                _cube.Release();
                Destroy(_cube);
            }
        }
    }
}

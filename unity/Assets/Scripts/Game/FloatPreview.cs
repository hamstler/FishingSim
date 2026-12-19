using FishingSim.Core.Methods;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Game
{
    /// <summary>
    /// The float seen close up in a small window of the HUD (the Godot version's UI/FloatCam; the user's play test of
    /// 0.22.5 missed it): a camera 1.6 m from the float on the angler's side, a little above the water, drawn into a
    /// 384x216 texture every other frame, only while the rod in hand fishes a float in the water and the option is on
    /// (Settings.FloatPreview). The camera skips HDRP's costly screen effects (volumetrics, screen-space reflections,
    /// occlusion and global illumination, contact shadows, motion vectors) and draws with FXAA.
    /// </summary>
    public sealed class FloatPreview : MonoBehaviour
    {
        public const int Width = 384, Height = 216;

        /// <summary>The camera's distance from the float (m) and its height over the water (m).</summary>
        private const float Distance = 1.6f, Height_ = 0.45f;

        public Fishing? Rod;
        public Transform? Angler;

        private Camera? _cam;
        private RenderTexture? _rt;
        private bool _drawn;

        /// <summary>The picture to show this frame, or null while the window is hidden.</summary>
        public RenderTexture? Texture => Showing && _drawn ? _rt : null;

        public bool Showing { get; private set; }

        private void Start()
        {
            _rt = new RenderTexture(Width, Height, 24) { name = "float_preview" };
            _rt.Create();
            var go = new GameObject("FloatPreviewCamera");
            go.transform.SetParent(transform, false);
            _cam = go.AddComponent<Camera>();
            _cam.targetTexture = _rt;
            _cam.fieldOfView = 32f;
            _cam.nearClipPlane = 0.05f;
            _cam.farClipPlane = 400f;
            _cam.enabled = false;
            var hd = HdLook.Camera(_cam);
            hd.antialiasing = HDAdditionalCameraData.AntialiasingMode.FastApproximateAntialiasing;
            hd.customRenderingSettings = true;
            var mask = hd.renderingPathCustomFrameSettingsOverrideMask;
            foreach (var f in new[] { FrameSettingsField.Volumetrics, FrameSettingsField.ReprojectionForVolumetrics, FrameSettingsField.SSR,
                         FrameSettingsField.SSAO, FrameSettingsField.SSGI, FrameSettingsField.ContactShadows, FrameSettingsField.MotionVectors,
                         FrameSettingsField.TransparentSSR, FrameSettingsField.VolumetricClouds })
            {
                mask.mask[(uint)f] = true;
                hd.renderingPathCustomFrameSettings.SetEnabled(f, false);
            }
            hd.renderingPathCustomFrameSettingsOverrideMask = mask;
        }

        private void LateUpdate()
        {
            if (_cam == null || Rod == null)
                return;
            bool want = Settings.FloatPreview && Rod.RodVisible && Rod.Method == FishingMethod.Float
                && Rod.State is RodState.Waiting or RodState.Nibble or RodState.Bite;
            if (!want)
            {
                Showing = _drawn = false;
                _cam.enabled = false;
                return;
            }
            Showing = true;
            var at = Rod.BobberPoint;
            var from = Angler != null ? Angler.position : at - Vector3.forward;
            var back = from - at;
            back.y = 0f;
            back = back.sqrMagnitude > 1e-4f ? back.normalized : Vector3.back;
            var pos = at + back * Distance;
            pos.y = Mathf.Max(at.y, 0f) + Height_;
            _cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(at + Vector3.up * 0.04f - pos, Vector3.up));
            // every other frame (the picture stays on screen between)
            bool draw = (Time.frameCount & 1) == 0;
            _cam.enabled = draw;
            _drawn |= draw;
        }

        private void OnDestroy()
        {
            if (_rt != null)
            {
                _rt.Release();
                Destroy(_rt);
            }
        }
    }
}

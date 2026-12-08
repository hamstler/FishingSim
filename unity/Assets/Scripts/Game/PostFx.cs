using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Game
{
    /// <summary>
    /// The camera's finish (GraphicsQuality.ApplyEnvironment in the Godot game), each part switched by its own option in
    /// Settings: ambient occlusion (half or full resolution), glow, sun shafts, height fog lit by the sun, sharpening,
    /// ACES tonemapping, contrast, saturation, the colour grade (realistic = mostly neutral, or the Nordic one) and a
    /// soft vignette. On HDRP these are the global Volume's overrides (HdLook) and the camera's HDRP data (anti-aliasing,
    /// TAA sharpening); the Built-in post shader (BuiltinShaders/Post.shader) is no longer drawn. Disabling the
    /// component turns the camera's post-processing off (the smoke test's "nopost" step).
    /// </summary>
    [RequireComponent(typeof(Camera))]
    public sealed class PostFx : MonoBehaviour
    {
        [SerializeField] public float Threshold = 1.15f, GlowIntensity = 0.7f, Contrast = 1.12f, Saturation = 1.1f, White = 6f;
        [SerializeField] public float AORadius = 1.2f, AOStrength = 1.6f;

        private HDAdditionalCameraData? _hd;

        private void OnEnable()
        {
            var cam = GetComponent<Camera>();
            cam.allowHDR = true;
            // post-processing back on (OnDisable's override off); HdLook.Camera decides whether the camera needs its
            // own frame settings (no shadows at all)
            if (cam.TryGetComponent<HDAdditionalCameraData>(out var was))
                was.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)FrameSettingsField.Postprocess] = false;
            _hd = HdLook.Camera(cam);
            Settings.Changed += Refresh;
        }

        private void OnDisable()
        {
            Settings.Changed -= Refresh;
            if (_hd == null)
                return;
            // the camera without post-processing (FrameSettings override)
            _hd.customRenderingSettings = true;
            _hd.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)FrameSettingsField.Postprocess] = true;
            _hd.renderingPathCustomFrameSettings.SetEnabled(FrameSettingsField.Postprocess, false);
        }

        private void Refresh()
        {
            HdLook.Camera(GetComponent<Camera>());
            HdLook.ApplySettings();
        }
    }
}

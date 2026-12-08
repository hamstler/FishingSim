using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// A fish model's look and its swimming (FS/Fish): its pictures on the fish shader, each renderer told how its mesh
    /// sits in the fish's frame (nose +Z, one unit long), and the swimming wave driven from here: the phase runs with the
    /// tail beat's frequency, the amplitude with the effort (a resting fish barely moves its tail, a fleeing one sweeps
    /// it). The hooked fish keeps Codex's skinned spine (HookedFishPose); its renderers get the frame only.
    /// </summary>
    internal sealed class FishSwim : MonoBehaviour
    {
        private static readonly int ToFish = Shader.PropertyToID("_ToFish");
        private static readonly int FromFish = Shader.PropertyToID("_FromFish");
        private static readonly int Phase = Shader.PropertyToID("_SwimPhase");
        private static readonly int Amp = Shader.PropertyToID("_SwimAmp");
        private static readonly int Wet = Shader.PropertyToID("_Wet");
        private static readonly Dictionary<Material, Material> Converted = new();
        private static readonly Dictionary<string, FishAnatomy> Anatomies = new();

        private readonly List<Renderer> _renderers = new();
        private readonly List<Renderer> _skins = new();
        private MaterialPropertyBlock _block = null!;
        private FishAnatomy _anatomy = FishAnatomy.None;
        private float _phase;

        /// <summary>The slime film: 1 in the water, drying towards ~0.2 on the bank (Fishing sets it by the air time).</summary>
        public float Wetness { get; set; } = 1f;

        /// <summary>The tail beats per second now (about 1 at rest .. 6 in a dash) and the sweep (of the length).</summary>
        public float Frequency { get; set; } = 1.2f;
        public float Amplitude { get; set; } = 0.03f;

        /// <summary>Puts a fish holder (ModelLibrary.Fish: its frame is the fish's) on FS/Fish and adds the swimming.</summary>
        public static FishSwim Dress(GameObject holder)
        {
            var swim = holder.AddComponent<FishSwim>();
            swim._block = new MaterialPropertyBlock();
            var toHolder = holder.transform.worldToLocalMatrix;
            var renderers = holder.GetComponentsInChildren<Renderer>(true);
            foreach (var r in renderers)
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                    if (mats[i] != null)
                        mats[i] = Convert(mats[i]);
                r.sharedMaterials = mats;
            }
            // the fins and the eye, worked out once per species from the model (stage 5: HDRP fish materials)
            string key = holder.name;
            if (!Anatomies.TryGetValue(key, out swim._anatomy))
                Anatomies[key] = swim._anatomy = FishAnatomy.Of(holder.transform, renderers, key);
            foreach (var r in renderers)
            {
                var m = toHolder * r.transform.localToWorldMatrix;
                swim._block.Clear();
                swim._block.SetMatrix(ToFish, m);
                swim._block.SetMatrix(FromFish, m.inverse);
                swim._anatomy.Apply(swim._block);
                r.SetPropertyBlock(swim._block);
                swim._renderers.Add(r);
            }
            swim._phase = Random.value * Mathf.PI * 2f;
            return swim;
        }

        /// <summary>A renderer whose mesh is already in the fish's frame (the hooked fish's skin): the frame only; with
        /// <paramref name="model"/> (the fish model it was made from) also the model's fins and eye, and its Wetness.</summary>
        public static void FrameOnly(Renderer r, Transform fish, FishSwim? model = null)
        {
            var block = new MaterialPropertyBlock();
            r.GetPropertyBlock(block);
            var m = fish.worldToLocalMatrix * r.transform.localToWorldMatrix;
            block.SetMatrix(ToFish, m);
            block.SetMatrix(FromFish, m.inverse);
            block.SetFloat(Amp, 0f);
            if (model != null)
            {
                model._anatomy.Apply(block);
                block.SetFloat(Wet, model.Wetness);
                model._skins.Add(r);
            }
            r.SetPropertyBlock(block);
        }

        private static Material Convert(Material src)
        {
            if (src.shader.name == "FS/Fish")
                return src;
            if (Converted.TryGetValue(src, out var done) && done != null)
                return done;
            var m = HdLook.Ready(new Material(Materials.Find("FS/Fish")) { name = src.name + " (fish)" });
            foreach (var n in new[] { "baseColorTexture", "_BaseMap", "_MainTex" })
                if (src.HasProperty(n) && src.GetTexture(n) is { } t)
                {
                    m.SetTexture("_MainTex", t);
                    if (src.HasProperty(n + "_ST"))
                        m.SetVector("_MainTex_ST", src.GetVector(n + "_ST"));
                    break;
                }
            foreach (var n in new[] { "normalTexture", "_BumpMap" })
                if (src.HasProperty(n) && src.GetTexture(n) is { } t)
                {
                    m.SetTexture("_BumpMap", t);
                    break;
                }
            foreach (var n in new[] { "baseColorFactor", "_BaseColor", "_Color" })
                if (src.HasProperty(n))
                {
                    m.SetColor("_Color", src.GetColor(n));
                    break;
                }
            // FishAsset.Foreign: matt-ish skin under a thin wet film (the files' own metal/roughness read as chrome)
            m.SetFloat("_Smooth", 0.46f);
            m.SetFloat("_Metal", 0.08f);
            return Converted[src] = m;
        }

        /// <summary>For the studio: the tail beat at a given phase (with Frequency 0 it stays there).</summary>
        public void SetPhase(float phase)
        {
            _phase = phase;
            Update();
        }

        private void Update()
        {
            float dt = Mathf.Min(Time.deltaTime, 0.05f);
            _phase = Mathf.Repeat(_phase + dt * Frequency * Mathf.PI * 2f, Mathf.PI * 2f);
            for (int i = 0; i < _renderers.Count; i++)
            {
                var r = _renderers[i];
                if (r == null || !r.enabled)
                    continue;
                r.GetPropertyBlock(_block);
                _block.SetFloat(Phase, _phase);
                _block.SetFloat(Amp, Amplitude);
                _block.SetFloat(Wet, Wetness);
                r.SetPropertyBlock(_block);
            }
            for (int i = 0; i < _skins.Count; i++)
            {
                var r = _skins[i];
                if (r == null || !r.enabled)
                    continue;
                r.GetPropertyBlock(_block);
                _block.SetFloat(Wet, Wetness);
                r.SetPropertyBlock(_block);
            }
        }
    }
}

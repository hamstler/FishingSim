using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Game.Marketing
{
    /// <summary>
    /// The director's camera: tagged MainCamera while it films (the underwater pass, the rain, the grass and the water's
    /// reflection follow the main camera), with the game's post-processing (PostFx/HdLook) and a Volume of its own for
    /// the depth of field (auto focus on the subject). <see cref="Place"/> keeps it out of the ground, the water (or under
    /// it for underwater takes) and solid geometry, and eases it so nothing jumps.
    /// </summary>
    internal sealed class ShotCamera
    {
        public Camera Camera { get; }
        public float Clearance { get; private set; }
        public float FocusDistance { get; private set; }

        private readonly Volume _volume;
        private readonly DepthOfField _dof;
        private readonly Lake _lake;
        private float _focusVelocity;

        /// <summary>Layers the camera never looks through for collisions (water 4, arms 29, studio 30).</summary>
        private const int SolidMask = ~((1 << 4) | (1 << 29) | (1 << 30) | (1 << 26) | (1 << 27) | (1 << 2));

        public ShotCamera(Camera player, Lake lake)
        {
            _lake = lake;
            var go = new GameObject("MarketingCamera");
            Camera = go.AddComponent<Camera>();
            Camera.enabled = false;
            Camera.cullingMask = player.cullingMask;
            Camera.nearClipPlane = 0.02f;
            Camera.farClipPlane = player.farClipPlane;
            Camera.allowHDR = true;
            Camera.depthTextureMode |= DepthTextureMode.Depth;
            go.AddComponent<PostFx>();

            var volumeGo = new GameObject("MarketingVolume");
            _volume = volumeGo.AddComponent<Volume>();
            _volume.isGlobal = true;
            _volume.priority = 500f;
            _volume.weight = 0f;
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            _dof = profile.Add<DepthOfField>(true);
            _dof.focusMode.Override(DepthOfFieldMode.Manual);
            _dof.quality.Override(2);   // high
            _volume.sharedProfile = profile;
        }

        /// <summary>Starts filming (true) into <paramref name="target"/>, or hands the main camera back to the angler.</summary>
        public void Film(bool on, Camera player, RenderTexture? target)
        {
            Camera.targetTexture = target;
            Camera.enabled = on;
            player.enabled = !on;
            player.tag = on ? "Untagged" : "MainCamera";
            Camera.tag = on ? "MainCamera" : "Untagged";
            if (on)
                HdLook.Camera(Camera);
            _volume.weight = 0f;
        }

        /// <summary>Depth of field on the subject: near blur in front of it, far blur behind (aperture 1.4 soft .. 8 sharp).</summary>
        public void Focus(bool on, float distance, float aperture, float dt)
        {
            if (!on)
            {
                _volume.weight = 0f;
                return;
            }
            FocusDistance = FocusDistance <= 0f ? distance : Mathf.SmoothDamp(FocusDistance, distance, ref _focusVelocity, 0.12f, Mathf.Infinity, Mathf.Max(dt, 1e-4f));
            float d = Mathf.Max(FocusDistance, 0.05f);
            // the in-focus band widens with the f-number and the distance (a thin lens' depth of field, roughly)
            float band = d * Mathf.Clamp(aperture / 16f, 0.04f, 0.6f) * (1f + d * 0.05f);
            _volume.weight = 1f;
            _dof.nearFocusStart.Override(Mathf.Max(0.01f, d - band * 6f));
            _dof.nearFocusEnd.Override(Mathf.Max(0.02f, d - band));
            _dof.farFocusStart.Override(d + band);
            _dof.farFocusEnd.Override(d + band * 8f + 0.5f);
        }

        /// <summary>
        /// Puts the camera at <paramref name="from"/> looking at <paramref name="at"/>, kept out of the ground, the pier
        /// deck and solid colliders (pulled towards the subject), above the waves (or under them when
        /// <paramref name="underwater"/>). Returns the place used.
        /// </summary>
        public Vector3 Place(Vector3 from, Vector3 at, float fov, bool underwater, bool free)
        {
            var p = from;
            if (!free)
            {
                // solid geometry between the subject and the camera: stop just in front of it
                var dir = p - at;
                float len = dir.magnitude;
                if (len > 0.05f && Physics.SphereCast(at, 0.06f, dir / len, out var hit, len, SolidMask, QueryTriggerInteraction.Ignore))
                    p = at + dir / len * Mathf.Max(0.05f, hit.distance - 0.05f);
                float ground = _lake.HeightAt(p.x, p.z);
                float water = Waves.HeightAt(p.x, p.z, Time.time);
                if (underwater)
                {
                    p.y = Mathf.Min(p.y, water - 0.12f);
                    p.y = Mathf.Max(p.y, ground + 0.12f);
                }
                else
                {
                    p.y = Mathf.Max(p.y, ground + 0.15f);
                    if (ground < water)
                        p.y = Mathf.Max(p.y, water + 0.04f);
                    if (Lake.OnPier(p.x, p.z) && p.y < WorldView.PierDeck + 0.12f && p.y > water - 0.05f)
                        p.y = WorldView.PierDeck + 0.12f;
                }
                Clearance = underwater ? Mathf.Min(water - p.y, p.y - ground) : p.y - Mathf.Max(ground, water);
            }
            else
                Clearance = float.PositiveInfinity;
            var look = at - p;
            if (look.sqrMagnitude < 1e-6f)
                look = Camera.transform.forward;
            Camera.transform.SetPositionAndRotation(p, Quaternion.LookRotation(look, Vector3.up));
            Camera.fieldOfView = fov;
            return p;
        }

        public void Destroy()
        {
            Object.Destroy(_volume.gameObject);
            Object.Destroy(Camera.gameObject);
        }
    }
}

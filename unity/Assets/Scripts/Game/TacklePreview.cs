using System;
using System.IO;
using FishingSim.Data;
using UnityEngine;
using Resource = FishingSim.Compat.Resource;

namespace FishingSim.Game
{
    /// <summary>Renders the selected tackle independently of the player's camera.</summary>
    internal sealed class TacklePreview : IDisposable
    {
        private const int Layer = 30;
        private readonly GameObject _stage = new("Inventory preview");
        private readonly Camera _camera;
        private GameObject? _model;
        private RenderTexture? _target;
        private Resource? _item;
        private string _modelId = "";
        private Quaternion _turn;
        private Bounds _bounds;
        private float _zoom;
        private bool _dirty;
        private int _renders;
        private LineData? _previewLine;
        private static readonly int ControlHint = "TacklePreview".GetHashCode();
        private static readonly string[] TintProperties = { "baseColorFactor", "_BaseColor", "_Color" };

        public TacklePreview()
        {
            _stage.transform.position = new Vector3(0f, -1000f, 0f);
            _camera = new GameObject("Camera").AddComponent<Camera>();
            _camera.transform.SetParent(_stage.transform, false);
            _camera.enabled = false;
            _camera.cullingMask = 1 << Layer;
            _camera.clearFlags = CameraClearFlags.SolidColor;
            _camera.backgroundColor = new Color(0.09f, 0.15f, 0.16f);
            _camera.orthographic = true;
            _camera.nearClipPlane = 0.01f;
            _camera.farClipPlane = 40f;
            _camera.allowHDR = false;
            HdLook.Studio(_camera, AddLight(new Vector3(28f, -35f, 0f), new Color(1f, .92f, .77f), 1.9f),
                AddLight(new Vector3(-32f, 148f, 0f), new Color(.55f, .8f, 1f), 1.5f));
        }

        private Light AddLight(Vector3 angles, Color color, float intensity)
        {
            var light = new GameObject("Studio light").AddComponent<Light>();
            light.transform.SetParent(_stage.transform, false);
            light.transform.localEulerAngles = angles;
            light.type = LightType.Directional;
            light.color = color;
            light.intensity = intensity;
            light.cullingMask = 1 << Layer;
            return light;
        }

        public bool Loading => _modelId.Length != 0 && !ModelLibrary.Settled(_modelId);

        private float _hookBent;

        /// <summary>The shown hook's wear (the angler's own hook: Profile.HookBent; 0 for a new one): opens its bend.</summary>
        public float HookBent
        {
            get => _hookBent;
            set
            {
                if (Mathf.Approximately(value, _hookBent))
                    return;
                _hookBent = value;
                if (_model != null && _item is HookData && FloatRig.OpenHook(_model, value))
                    _dirty = true;
            }
        }

        public bool Draw(Rect area, Resource item, LineData? mountedLine = null)
        {
            if (!ReferenceEquals(_item, item) || !ReferenceEquals(_previewLine, mountedLine))
            {
                Select(item);
                _previewLine = mountedLine;
            }
            if (_model == null)
            {
                if (_modelId.Length == 0 || !ModelLibrary.Has(_modelId) || !PrepareModel(item))
                    return false;
            }

            Orbit(area);
            if (Event.current.type != EventType.Repaint)
                return true;
            int width = Mathf.Max(1, Mathf.RoundToInt(area.width * 1.5f));
            int height = Mathf.Max(1, Mathf.RoundToInt(area.height * 1.5f));
            if (_target == null || _target.width != width || _target.height != height)
            {
                ReleaseTarget();
                _target = new RenderTexture(width, height, 16) { name = "Tackle preview" };
                _camera.targetTexture = _target;
                _dirty = true;
            }
            if (_dirty)
            {
                _renders = 3;
                _dirty = false;
            }
            // HDRP: a camera's first frames set up its history (exposure, anti-aliasing), so a change is drawn a few times
            if (_renders > 0)
            {
                _renders--;
                Render(width / (float)height);
                if (_renders == 0 && Smoke.Enabled)
                    LogCentre();
            }
            GUI.DrawTexture(area, _target, ScaleMode.StretchToFill, false);   // HDRP's colour buffer has no alpha
            return true;
        }

        private void Select(Resource item)
        {
            if (_model != null)
            {
                _model.SetActive(false);
                UnityEngine.Object.Destroy(_model);
            }
            _model = null;
            _item = item;
            _modelId = item switch
            {
                // the item's own model, also when the factory pair stands in the hands for Meshy items
                RodData rod => !string.IsNullOrEmpty(rod.Model) && (!FactoryRod.Is(rod.Model) || ShownGear.Has(rod.Model)) ? rod.Model : ShownGear.Rod(rod),
                ReelData reel => !string.IsNullOrEmpty(reel.Model) && (!FactoryReel.Is(reel.Model) || ShownGear.Has(reel.Model)) ? reel.Model : ShownGear.Reel(reel),
                // the hook item's factory model (tools/equipment_factory/cad/hook_series.py), real size
                HookData hook => "hooks/" + hook.ItemId,
                // the lure's factory model in its colourway (FactoryLure), the hero alone
                BaitData bait when FactoryLure.ModelOf(bait) is { } lure => lure,
                FishSpecies fish => "fish/" + Path.GetFileNameWithoutExtension(fish.ResourcePath),
                _ => "",
            };
            if (_modelId.Length != 0)
                ModelLibrary.Start(_modelId);
            _turn = item switch
            {
                RodData => Quaternion.Euler(0f, -15f, -62f),
                HookData => Quaternion.Euler(0f, -20f, 0f),
                BaitData => Quaternion.Euler(8f, -70f, 0f),
                FishSpecies => Quaternion.Euler(3f, -82f, -3f),
                _ => Quaternion.Euler(18f, -35f, -14f),
            };
            _zoom = 1f;
        }

        private bool PrepareModel(Resource item)
        {
            var model = item is FishSpecies fish
                ? ModelLibrary.Fish(Path.GetFileNameWithoutExtension(fish.ResourcePath))
                : item is BaitData bait && FactoryLure.Is(_modelId)
                    ? FactoryLure.Spawn(_modelId, bait.Colourway, _stage.transform, false)
                    : ModelLibrary.Spawn(_modelId, _stage.transform);
            if (model == null)
                return false;
            _model = model;
            if (item is HookData)
                FloatRig.OpenHook(model, _hookBent);
            if (item is FishSpecies)
                model.transform.SetParent(_stage.transform, false);

            Color tint = Color.white;
            if (item is RodData && FactoryRod.Is(_modelId))
            {
                // a factory rod: its sections at their real length on its own joints, its own materials
                float section = FactoryRod.Section(_modelId) ?? Fishing.SectionLength(null);
                for (int i = 0; i < 10; i++)
                    if (ModelLibrary.Find(model.transform, $"Seg{i}") is { } segment)
                    {
                        segment.SetParent(model.transform, false);
                        segment.localPosition = new Vector3(0f, Fishing.BlankStart + i * section, 0f);
                        segment.localRotation = Quaternion.identity;
                        segment.localScale = Vector3.one;
                    }
            }
            else if (item is RodData rod)
            {
                float section = Fishing.SectionLength(rod);
                bool dressed = TackleLook.DressRod(model, _modelId, rod) != null;
                for (int i = 0; i < 10; i++)
                    if (ModelLibrary.Find(model.transform, $"Seg{i}") is { } segment)
                    {
                        segment.SetParent(model.transform, false);
                        segment.localPosition = new Vector3(0f, Fishing.BlankStart + i * section, 0f);
                        segment.localRotation = Quaternion.identity;
                        TackleLook.FitLength(segment, section, i == 9);
                    }
                if (!dressed)
                    tint = new Color(rod.ModelTint.R, rod.ModelTint.G, rod.ModelTint.B);
            }
            else if (item is ReelData factory && FactoryReel.Is(_modelId))
            {
                FactoryReel.Dress(model);
                TackleLook.DressTextured(model, new Color(factory.ModelTint.R, factory.ModelTint.G, factory.ModelTint.B));
            }
            else if (item is ReelData reel)
            {
                TackleLook.DressTextured(model, new Color(reel.ModelTint.R, reel.ModelTint.G, reel.ModelTint.B));
                if (ModelLibrary.Json(_modelId) is { } json && JsonUtility.FromJson<Fishing.ReelFrame>(json) is { } frames)
                {
                    Fishing.AssembleReel(model.transform, frames);
                    if (frames.rotor is { Length: 3 } r)
                    {
                        var rotorAt = new Vector3(-r[0], r[1], r[2]);
                        var shape = ReelSizes.Of(reel);
                        Fishing.DressSpool(model.transform, _modelId, rotorAt, _previewLine, shape);
                        ReelSizes.Apply(model.transform, shape, rotorAt, Vector3.right);
                    }
                }
            }

            var renderers = model.GetComponentsInChildren<Renderer>();
            if (renderers.Length == 0)
            {
                UnityEngine.Object.Destroy(model);
                _model = null;
                _modelId = "";
                return false;
            }
            _bounds = renderers[0].bounds;
            var properties = new MaterialPropertyBlock();
            foreach (var renderer in renderers)
            {
                renderer.gameObject.layer = Layer;
                renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                renderer.receiveShadows = false;
                _bounds.Encapsulate(renderer.bounds);
                var materials = renderer.sharedMaterials;
                for (int i = 0; i < materials.Length; i++)
                {
                    var material = materials[i];
                    if (material == null)
                        continue;
                    foreach (var property in TintProperties)
                        if (material.HasProperty(property))
                        {
                            properties.Clear();
                            renderer.GetPropertyBlock(properties, i);
                            properties.SetColor(property, material.GetColor(property) * tint);
                            renderer.SetPropertyBlock(properties, i);
                            break;
                        }
                }
            }
            _bounds.center -= _stage.transform.position;
            _dirty = true;
            return true;
        }

        private void Orbit(Rect area)
        {
            var input = Event.current;
            int control = GUIUtility.GetControlID(ControlHint, FocusType.Passive, area);
            switch (input.GetTypeForControl(control))
            {
                case EventType.MouseDown when input.button == 0 && area.Contains(input.mousePosition):
                    GUIUtility.hotControl = control;
                    input.Use();
                    break;
                case EventType.MouseDrag when GUIUtility.hotControl == control:
                    _turn = Quaternion.Euler(input.delta.y * .5f, -input.delta.x * .5f, 0f) * _turn;
                    _dirty = true;
                    input.Use();
                    break;
                case EventType.MouseUp when GUIUtility.hotControl == control:
                    GUIUtility.hotControl = 0;
                    input.Use();
                    break;
                case EventType.ScrollWheel when area.Contains(input.mousePosition):
                    _zoom = Mathf.Clamp(_zoom * Mathf.Exp(-input.delta.y * .08f), .75f, 3f);
                    _dirty = true;
                    input.Use();
                    break;
            }
        }

        private void Render(float aspect)
        {
            var model = _model!.transform;
            model.localRotation = _turn;
            model.localPosition = -(_turn * _bounds.center);
            Vector3 extent = _bounds.extents;
            Vector3 x = _turn * new Vector3(extent.x, 0f, 0f);
            Vector3 y = _turn * new Vector3(0f, extent.y, 0f);
            Vector3 z = _turn * new Vector3(0f, 0f, extent.z);
            float horizontal = Mathf.Abs(x.x) + Mathf.Abs(y.x) + Mathf.Abs(z.x);
            float vertical = Mathf.Abs(x.y) + Mathf.Abs(y.y) + Mathf.Abs(z.y);
            _camera.aspect = aspect;
            _camera.orthographicSize = Mathf.Max(.003f, Mathf.Max(horizontal / aspect, vertical) * 1.18f / _zoom);
            _camera.transform.localPosition = new Vector3(0f, 0f, -Mathf.Max(2f, extent.magnitude * 3f));
            HdLook.StudioRender(_camera);
        }

        /// <summary>The smoke run: the picture's middle texel (an empty studio shows the background colour).</summary>
        private void LogCentre()
        {
            if (_target == null)
                return;
            var prev = RenderTexture.active;
            RenderTexture.active = _target;
            var t = new Texture2D(1, 1, TextureFormat.RGBA32, false);
            t.ReadPixels(new Rect(_target.width / 2, _target.height / 2, 1, 1), 0, 0);
            RenderTexture.active = prev;
            Debug.Log($"PREVIEW {_modelId}: centre {(Color32)t.GetPixel(0, 0)}, {_target.width}x{_target.height}");
            UnityEngine.Object.Destroy(t);
            var full = new Texture2D(_target.width, _target.height, TextureFormat.RGBA32, false);
            RenderTexture.active = _target;
            full.ReadPixels(new Rect(0, 0, _target.width, _target.height), 0, 0);
            full.Apply(false);
            RenderTexture.active = prev;
            Smoke.SaveFull(full, "preview_" + _modelId.Replace('/', '_'));
            UnityEngine.Object.Destroy(full);
        }

        private void ReleaseTarget()
        {
            if (_target == null)
                return;
            if (_camera != null)
                _camera.targetTexture = null;
            _target.Release();
            UnityEngine.Object.Destroy(_target);
            _target = null;
        }

        public void Dispose()
        {
            ReleaseTarget();
            UnityEngine.Object.Destroy(_stage);
        }
    }
}

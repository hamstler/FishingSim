using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game;

/// <summary>GPU skinning for the one fish on the line. Distances in the model frame are fractions of its length.</summary>
internal sealed class HookedFishPose : MonoBehaviour
{
    private readonly Transform[] _spine = new Transform[6];
    private readonly List<Mesh> _owned = new();
    private readonly List<MeshRenderer> _originals = new();
    private Transform _hook = null!;
    private Material _wireMaterial = null!;
    private SkinnedMeshRenderer? _lipSkin;
    private float _phase, _hookLength;
    private static readonly Vector3 Eye = new(0f, .18f, .84f);
    internal Vector3 EyePosition => _hook.TransformPoint(Eye);

    internal void Bind(Transform model, int hookSize)
    {
        // All model-library fish are normalized with the nose pointing along +Z.
        var filters = model.GetComponentsInChildren<MeshFilter>(true);
        Vector3 lip = new(0f, 0f, .5f);
        float best = float.PositiveInfinity;
        for (int i = 0; i < _spine.Length; i++)
        {
            var joint = new GameObject(i == 0 ? "Head" : "Spine" + i).transform;
            joint.SetParent(i == 0 ? transform : _spine[i - 1], false);
            joint.localPosition = Vector3.forward * (i == 0 ? .49f : -.17f);
            _spine[i] = joint;
        }
        foreach (var f in filters)
        {
            var src = f.sharedMesh;
            if (src == null || !src.isReadable || !f.TryGetComponent<MeshRenderer>(out var original)) continue;
            var mesh = Instantiate(src);
            _owned.Add(mesh);
            var points = src.vertices;
            var normals = src.normals;
            var tangents = src.tangents;
            var weights = new BoneWeight[points.Length];
            bool containsLip = false;
            var toFish = transform.worldToLocalMatrix * f.transform.localToWorldMatrix;
            var normalToFish = toFish.inverse.transpose;
            for (int i = 0; i < points.Length; i++)
            {
                Vector3 p = toFish.MultiplyPoint3x4(points[i]);
                points[i] = p;
                if (i < normals.Length) normals[i] = normalToFish.MultiplyVector(normals[i]).normalized;
                if (i < tangents.Length)
                {
                    Vector3 tangent = toFish.MultiplyVector(tangents[i]).normalized;
                    tangents[i] = new Vector4(tangent.x, tangent.y, tangent.z, tangents[i].w);
                }
                // Select a surface vertex just below the forward lip, slightly to one side.
                float score = (p - new Vector3(.011f, -.018f, .499f)).sqrMagnitude;
                if (p.z >= .32f && score < best)
                {
                    best = score;
                    lip = p;
                    containsLip = true;
                }
                float segment = Mathf.Clamp((.32f - p.z) / .17f, 0f, _spine.Length - 1);
                int bone = Mathf.FloorToInt(segment);
                float blend = segment - bone;
                weights[i] = new BoneWeight { boneIndex0 = bone, boneIndex1 = Mathf.Min(bone + 1, _spine.Length - 1),
                    weight0 = 1f - blend, weight1 = blend };
            }
            // Use the same normalized coordinates for the skin and the hook.
            var skin = new GameObject("Swimming skin").AddComponent<SkinnedMeshRenderer>();
            skin.transform.SetParent(transform, false);
            var bind = new Matrix4x4[_spine.Length];
            for (int i = 0; i < bind.Length; i++) bind[i] = _spine[i].worldToLocalMatrix * transform.localToWorldMatrix;
            mesh.vertices = points;
            if (normals.Length > 0) mesh.normals = normals;
            if (tangents.Length > 0) mesh.tangents = tangents;
            mesh.bindposes = bind;
            mesh.boneWeights = weights;
            skin.sharedMesh = mesh;
            skin.bones = _spine;
            skin.rootBone = transform;
            skin.sharedMaterials = original.sharedMaterials;
            if (containsLip) _lipSkin = skin;
            FishSwim.FrameOnly(skin, transform, model.GetComponent<FishSwim>());      // the skin's mesh is in the fish's frame; the spine bends it
            skin.localBounds = new Bounds(Vector3.zero, new Vector3(1.4f, 1.4f, 1.6f));
            original.enabled = false;
            _originals.Add(original);
        }
        _hook = new GameObject("Hook at lip").transform;
        _hook.SetParent(_spine[0], false);
        _hook.position = transform.TransformPoint(lip);
        // A J hook. The penetrating point is the local origin, the leader ties into the eye.
        var kit = new MeshKit();
        var metal = new Color(.26f, .25f, .21f);
        Vector3[] curve = { Vector3.zero, new(0,-.12f,-.08f), new(0,-.29f,-.09f), new(0,-.37f,.04f),
            new(0,-.34f,.18f), new(0,-.19f,.30f), new(0,.12f,.79f) };
        for (int i = 1; i < curve.Length; i++) kit.Tube(curve[i-1], curve[i], i == 1 ? .002f : .025f, .025f, 8, metal, metal);
        for (int i = 0; i < 12; i++)
        {
            Vector3 Ring(int n) => Eye + new Vector3(0, Mathf.Cos(n * Mathf.PI / 6), Mathf.Sin(n * Mathf.PI / 6)) * .077f;
            kit.Tube(Ring(i), Ring(i + 1), .016f, .016f, 8, metal, metal);
        }
        var wire = kit.ToMesh("Hook wire");
        _owned.Add(wire);
        _hook.gameObject.AddComponent<MeshFilter>().sharedMesh = wire;
        _wireMaterial = Materials.Lit(.7f, 0f);
        _hook.gameObject.AddComponent<MeshRenderer>().sharedMaterial = _wireMaterial;
        _hookLength = Mathf.Clamp(.023f * Mathf.Pow(.93f, hookSize), .005f, .04f);
        ScaleHook();
    }

    private void ScaleHook() => _hook.localScale = Vector3.one * (_hookLength / Mathf.Max(.001f, transform.lossyScale.x));

    internal void Swim(float dt, float speed, float stamina, bool burst, Vector3 tip)
    {
        float effort = Mathf.Clamp01(speed * .36f + stamina * .22f + (burst ? .42f : 0f));
        _phase = Mathf.Repeat(_phase + dt * Mathf.Lerp(6f, 22f, effort), 2f * Mathf.PI);
        for (int i = 0; i < _spine.Length; i++)
        {
            float t = i / (float)(_spine.Length - 1);
            float angle = Mathf.Sin(_phase - 2.8f * t) * Mathf.Lerp(2f, 15f, t) * (.45f + effort);
            _spine[i].localRotation = Quaternion.Euler(0f, angle, 0f);
        }
        ScaleHook();
        var pull = tip - _hook.position;
        if (pull.sqrMagnitude > .0001f)
            _hook.rotation = Quaternion.LookRotation(pull, transform.up) * Quaternion.FromToRotation(Eye.normalized, Vector3.forward);
    }

    internal void Release()
    {
        foreach (var original in _originals) if (original != null) original.enabled = true;
        gameObject.SetActive(false);
        Destroy(gameObject);
    }

    internal void Unhook() => _hook.gameObject.SetActive(false);

    internal float MeasureLipGap()
    {
        if (_lipSkin == null) return float.PositiveInfinity;
        var snapshot = new Mesh();
        _lipSkin.BakeMesh(snapshot, false);
        // The baked vertices include the rig's world scale and exclude its position and rotation.
        var skin = _lipSkin.transform;
        Vector3 target = Quaternion.Inverse(skin.rotation) * (_hook.position - skin.position);
        float squared = float.PositiveInfinity;
        foreach (var vertex in snapshot.vertices)
            squared = Mathf.Min(squared, (vertex - target).sqrMagnitude);
        Destroy(snapshot);
        return Mathf.Sqrt(squared);
    }

    private void OnDestroy()
    {
        foreach (var mesh in _owned) Destroy(mesh);
        if (_wireMaterial != null) Destroy(_wireMaterial);
    }
}

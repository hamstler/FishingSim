using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game;

/// <summary>Aligns the reel's existing foot with the rendered underside of the rod's existing reel seat.</summary>
internal sealed class ReelMount
{
    private const float CentreY = 0.1f;
    private const float FootTop = -0.0125f;
    internal static readonly Vector3 FootDatum = new(0f, CentreY, FootTop);
    internal static readonly (float Rear, float Front) BuiltFoot = (-0.025f, 0.025f);
    private static readonly Dictionary<Mesh, (float Rear, float Front)> Feet = new();
    private Transform? _handle;
    private (float Rear, float Front) _fitted;

    public Transform Socket { get; }

    public ReelMount(Transform rodFrame)
    {
        Socket = new GameObject("ReelSeat").transform;
        Socket.SetParent(rodFrame, false);
        Socket.localPosition = FootDatum;
    }

    public static (float Rear, float Front) Foot(Transform model)
    {
        if (ModelLibrary.Find(model, "Body")?.GetComponent<MeshFilter>()?.sharedMesh is not { } mesh)
            return BuiltFoot;
        if (Feet.TryGetValue(mesh, out var cached))
            return cached;
        float rear = 0f, front = 0f;
        foreach (var v in mesh.vertices)
        {
            float along = v.y - CentreY;
            if (v.z < FootTop - 0.003f || Mathf.Abs(along) > 0.06f || Mathf.Abs(v.x) > 0.020f)
                continue;
            rear = Mathf.Min(rear, along);
            front = Mathf.Max(front, along);
        }
        var result = rear < -0.008f && front > 0.008f ? (rear, front) : BuiltFoot;
        Feet[mesh] = result;
        return result;
    }

    /// <param name="mount">A factory rod's ReelMount from its json (the seat's centre along the rod): the handles
    /// differ by style, so it is read, not listed.</param>
    public void Fit(Transform handle, string rodId, (float Rear, float Front) foot, float scale, Vector3? mount = null)
    {
        var fitted = (Rear: foot.Rear * scale, Front: foot.Front * scale);
        if (_handle == handle && _fitted == fitted)
            return;
        _handle = handle;
        _fitted = fitted;
        // a factory rod's ReelMount is the seat itself (Project Precision's drawing, docs/montaz_3_wedki_3_kolowrotki.jpg):
        // the foot goes exactly there and square to the rod; the surface search below set it 5.7 mm off on the Raiden
        // (game round 56, rule M0: <= 1 mm), measuring the hoods' underside instead of the seat's
        if (mount is { } exact)
        {
            // the json's point is in the rod model's frame (the handle's parent), which may stand off the rod's frame
            var model = handle.parent != null ? handle.parent : Socket.parent;
            Socket.localPosition = Socket.parent.InverseTransformPoint(model.TransformPoint(exact));
            Socket.localRotation = Quaternion.Inverse(Socket.parent.rotation) * model.rotation;
            return;
        }
        // Centres of the existing hardware, measured along the imported handles in rod metres.
        float seatY = mount is { } m ? m.y : rodId switch
        {
            "rods/carp_borealis" => 0.127f,
            "rods/feeder_borealis" => 0.067f,
            "rods/feeder_ironwood" => 0.124f,
            "rods/feeder_ostoja" => 0.070f,
            "rods/float_borealis" => 0.045f,
            "rods/float_fjordline" => 0.092f,
            "rods/float_ostoja" => 0.086f,
            "rods/spin_hokuto" => 0.049f,
            "rods/spin_kaminari" => 0.062f,
            _ => CentreY,
        };

        const int samples = 7;
        var surface = new float[samples];
        for (int i = 0; i < samples; i++) surface[i] = float.PositiveInfinity;
        float rear = fitted.Rear + 0.0025f, front = fitted.Front - 0.0025f;
        float step = (front - rear) / (samples - 1);
        foreach (var part in handle.GetComponentsInChildren<MeshFilter>())
        {
            if (part.sharedMesh is not { } mesh)
                continue;
            var toRod = Socket.parent.worldToLocalMatrix * part.transform.localToWorldMatrix;
            var vertices = mesh.vertices;
            for (int v = 0; v < vertices.Length; v++)
                vertices[v] = toRod.MultiplyPoint3x4(vertices[v]);
            for (int sub = 0; sub < mesh.subMeshCount; sub++)
            {
                int[] triangles = mesh.GetTriangles(sub);
                for (int j = 0; j < triangles.Length; j += 3)
                {
                    Vector3 a = vertices[triangles[j]], b = vertices[triangles[j + 1]], c = vertices[triangles[j + 2]];
                    // Sample the lower face along the centre of the foot. This is a ray test in rod space.
                    float minY = Mathf.Min(a.y, Mathf.Min(b.y, c.y)), maxY = Mathf.Max(a.y, Mathf.Max(b.y, c.y));
                    if (maxY < seatY + rear || minY > seatY + front ||
                        Mathf.Min(a.x, Mathf.Min(b.x, c.x)) > 0f || Mathf.Max(a.x, Mathf.Max(b.x, c.x)) < 0f)
                        continue;
                    Vector3 ab = b - a, ac = c - a;
                    float area = ab.x * ac.y - ab.y * ac.x;
                    if (Mathf.Abs(area) < 1e-10f)
                        continue;
                    for (int i = 0; i < samples; i++)
                    {
                        float dy = seatY + rear + i * step - a.y;
                        float u = (-a.x * ac.y - dy * ac.x) / area;
                        float v = (ab.x * dy + ab.y * a.x) / area;
                        if (u >= -0.0001f && v >= -0.0001f && u + v <= 1.0001f)
                            surface[i] = Mathf.Min(surface[i], a.z + ab.z * u + ac.z * v);
                    }
                }
            }
        }
        float slope = float.IsFinite(surface[0]) && float.IsFinite(surface[^1])
            ? Mathf.Clamp((surface[^1] - surface[0]) / (front - rear), -0.14f, 0.14f)
            : 0f;
        float depth = float.PositiveInfinity;
        for (int i = 0; i < samples; i++)
            depth = Mathf.Min(depth, surface[i] - (rear + i * step) * slope);
        // A small overlap removes the light gap at the contact without burying the foot.
        Socket.localPosition = new Vector3(0f, seatY, float.IsFinite(depth) ? depth + 0.00045f : FootTop);
        Socket.localRotation = Quaternion.AngleAxis(Mathf.Atan(slope) * Mathf.Rad2Deg, Vector3.right);
    }

    public void Attach(Transform reel, float scale)
    {
        reel.SetParent(Socket, false);
        reel.localScale = Vector3.one * scale;
        reel.localPosition = -FootDatum * scale;
    }
}

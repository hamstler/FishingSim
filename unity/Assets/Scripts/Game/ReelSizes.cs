using System.Collections.Generic;
using FishingSim.Data;
using UnityEngine;
using Object = UnityEngine.Object;

namespace FishingSim.Game
{
    /// <summary>
    /// One reel series, one Meshy model: each size gets its own shape made from that model, the way a real series
    /// differs from size to size. The whole reel grows with ReelData.ModelScale; on top of that the spool is as thick
    /// and as long as SpoolCapacity's table gives for the size (a 1000's spool is fat for its small body, a big reel's
    /// long), the crank's arm is shorter on the big sizes and the knob keeps nearly the same size for the fingers.
    /// The model's parts are reshaped as they are put together (Apply, after Fishing.AssembleReel and DressSpool, which
    /// find the painted line, the spool and the rotor's winding on the modelled shape); the meshes belong to that copy
    /// of the model and go with it.
    /// </summary>
    public static class ReelSizes
    {
        /// <summary>The size each Meshy reel was modelled as (the series' middle size, ModelScale 1).</summary>
        private static readonly Dictionary<string, float> Modelled = new()
        {
            ["reels/small_hokuto"] = 2000f,
            ["reels/small_fjordline"] = 2000f,
            ["reels/medium_hokuto"] = 4000f,
            ["reels/baitrunner_fjordline"] = 8000f,
            ["reels/baitrunner_kaminari"] = 8000f,
            ["reels/big_ironwood"] = 12000f,
        };

        /// <summary>The spool's rear along the rotor's axis (m in front of the rotor's pivot): it grows forwards from here.</summary>
        private const float SpoolRear = 0.024f;

        public readonly struct Shape
        {
            /// <summary>The spool's (and the rotor's arms') radius against the model scaled whole.</summary>
            public readonly float Radial;
            /// <summary>The spool's length along its axis.</summary>
            public readonly float Axial;
            /// <summary>The crank arm's length.</summary>
            public readonly float Arm;
            /// <summary>The knob's size.</summary>
            public readonly float Knob;
            /// <summary>The knob's form against the model's: along the arm, across it (flat to the turn) and along its own
            /// axis (a slim I-knob on the small sizes, a round power knob on the big ones).</summary>
            public readonly Vector3 KnobForm;

            public Shape(float radial, float axial, float arm, float knob, Vector3 knobForm)
            {
                Radial = radial;
                Axial = axial;
                Arm = arm;
                Knob = knob;
                KnobForm = knobForm;
            }

            public bool Identity => Mathf.Abs(Radial - 1f) < 0.004f && Mathf.Abs(Axial - 1f) < 0.004f
                && Mathf.Abs(Arm - 1f) < 0.004f && Mathf.Abs(Knob - 1f) < 0.004f && (KnobForm - Vector3.one).sqrMagnitude < 1e-5f;

            /// <summary>A point of the spool's axis (m in front of the rotor's pivot) after the spool grew or shrank.</summary>
            public float AlongAxis(float dy) => dy > SpoolRear ? SpoolRear + (dy - SpoolRear) * Axial : dy;

            public override string ToString() =>
                $"spool r x{Radial:0.000} len x{Axial:0.000}, arm x{Arm:0.000}, knob x{Knob:0.000} form {KnobForm.x:0.00}/{KnobForm.y:0.00}/{KnobForm.z:0.00}";
        }

        public static readonly Shape Same = new(1f, 1f, 1f, 1f, Vector3.one);

        /// <summary>The knob a size has: 0 a slim I-knob (up to 1500), 1 a round one (2000 to 5000), 2 a big power knob
        /// (6000 up).</summary>
        private static int KnobClass(float size) => size <= 1500f ? 0 : size < 6000f ? 1 : 2;

        /// <summary>(along the arm, across, along its axis) taking a knob of one class to another's.</summary>
        private static readonly Vector3[] KnobForms =
        {
            new(1.22f, 0.6f, 1.08f),     // slim: a flat paddle along the arm
            Vector3.one,
            new(1.2f, 1.2f, 1.12f),      // power: a bigger, longer round knob
        };

        /// <summary>The reel's shape against its model (Same for a reel without a size or on a model of its own).</summary>
        public static Shape Of(ReelData? reel)
        {
            if (reel == null || !Modelled.TryGetValue(reel.Model, out float modelled))
                return Same;
            float size = Core.Physics.SpoolCapacity.SizeFromName(reel.DisplayName, reel.LineCapacity);
            float g = reel.ModelScale > 0.1f ? reel.ModelScale : 1f;
            var (r, w) = Spool(size);
            var (r0, w0) = Spool(modelled);
            var from = KnobForms[KnobClass(modelled)];
            var to = KnobForms[KnobClass(size)];
            return new Shape(
                Mathf.Clamp(r / r0 / g, 0.85f, 1.18f),
                Mathf.Clamp(w / w0 / g, 0.85f, 1.2f),
                Mathf.Clamp(Mathf.Pow(g, -0.35f), 0.85f, 1.15f),
                Mathf.Clamp(Mathf.Pow(g, -0.6f), 0.8f, 1.2f),
                new Vector3(to.x / from.x, to.y / from.y, to.z / from.z));
        }

        /// <summary>SpoolCapacity's spool (full radius, width), carried on past the table's ends on the size's logarithm.</summary>
        private static (float R, float W) Spool(float size)
        {
            const float lo = 1000f, hi = 10000f;
            float s = Mathf.Clamp(size, lo, hi);
            var (r, _, w) = Core.Physics.SpoolCapacity.Spool(s);
            if (size > hi || size < lo)
            {
                float edge = size > hi ? hi : lo, next = size > hi ? 8000f : 2500f;
                var (rn, _, wn) = Core.Physics.SpoolCapacity.Spool(next);
                float k = Mathf.Log(size / edge) / Mathf.Log(edge / next);
                r += (r - rn) * k;
                w += (w - wn) * k;
            }
            return (r, w);
        }

        /// <summary>Reshapes an assembled reel model: the body's spool, the rotor and the bail about the spool's axis
        /// through <paramref name="rotorAt"/> (the model's frame), the crank about its hub. Returns the bail's new turning axis
        /// (the rotor's frame) for <paramref name="bailAxis"/>.</summary>
        public static Vector3 Apply(Transform model, Shape shape, Vector3 rotorAt, Vector3 bailAxis)
        {
            if (shape.Identity)
                return bailAxis;
            Transform? rotorPivot = null, crankPivot = null, bailPivot = null;
            foreach (var t in model.GetComponentsInChildren<Transform>(true))
                switch (t.name)
                {
                    case "RotorPivot": rotorPivot = t; break;
                    case "CrankPivot": crankPivot = t; break;
                    case "BailPivot": bailPivot = t; break;
                }
            // the bail turns about its two ends: they move with the rotor's arms
            Vector3 bailFrom = Vector3.zero, bailTo = Vector3.zero;
            if (bailPivot != null && rotorPivot != null)
            {
                bailFrom = bailPivot.localPosition;
                bailTo = Rotor(bailFrom, shape, out _);
                bailAxis = Rotor(bailFrom + bailAxis * 0.01f, shape, out _) - bailTo;
                bailAxis.Normalize();
                bailPivot.localPosition = bailTo;
            }
            var owned = model.gameObject.AddComponent<OwnedMeshes>();
            foreach (var mf in model.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.sharedMesh is not { isReadable: true } mesh || Under(mf.transform, "SpoolLine", model))
                    continue;
                Mesh made;
                if (crankPivot != null && Under(mf.transform, crankPivot))
                {
                    var m = crankPivot.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                    made = Crank(mesh, m, shape);
                }
                else if (rotorPivot != null && Under(mf.transform, rotorPivot))
                {
                    // the bail's vertices as they were (its pivot already moved): back from the old pivot
                    var m = rotorPivot.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                    if (bailPivot != null && Under(mf.transform, bailPivot))
                        m = Matrix4x4.Translate(bailFrom - bailTo) * m;
                    var back = (rotorPivot.worldToLocalMatrix * mf.transform.localToWorldMatrix).inverse;
                    made = Reshape(mesh, m, back, shape, rotorFrame: true);
                }
                else
                {
                    var m = model.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                    var toRotor = Matrix4x4.Translate(-rotorAt) * m;
                    made = Reshape(mesh, toRotor, toRotor.inverse, shape, rotorFrame: false);
                }
                mf.sharedMesh = made;
                owned.Meshes.Add(made);
            }
            return bailAxis;
        }

        private static bool Under(Transform t, Transform ancestor)
        {
            for (var p = t; p != null; p = p.parent)
                if (p == ancestor)
                    return true;
            return false;
        }

        private static bool Under(Transform t, string name, Transform root)
        {
            for (var p = t; p != null && p != root; p = p.parent)
                if (p.name == name)
                    return true;
            return false;
        }

        private static float Smooth(float a, float b, float v)
        {
            float t = Mathf.Clamp01((v - a) / (b - a));
            return t * t * (3f - 2f * t);
        }

        /// <summary>A point of the rotor (its frame: the spool's axis is y through the origin): its cup widens towards
        /// the front, its arms and the bail stand off the spool as far as the spool grew; ahead of the spool's rear it
        /// stretches with the spool. <paramref name="scale"/> = (radial, axial) at the point.</summary>
        private static Vector3 Rotor(Vector3 q, Shape shape, out Vector2 scale)
        {
            float sr = 1f + (shape.Radial - 1f) * Smooth(-0.01f, 0.03f, q.y);
            float sy = q.y > SpoolRear ? shape.Axial : 1f;
            scale = new Vector2(sr, sy);
            return new Vector3(q.x * sr, shape.AlongAxis(q.y), q.z * sr);
        }

        /// <summary>A point of the body relative to the rotor's pivot: the spool (in front of the rotor, within 45 mm of
        /// the axis) grows radially and lengthwise; the gearbox, the stem and the foot stay.</summary>
        private static Vector3 Body(Vector3 q, Shape shape, out Vector2 scale)
        {
            float rr = Mathf.Sqrt(q.x * q.x + q.z * q.z);
            float spool = Smooth(0.016f, 0.026f, q.y) * (1f - Smooth(0.04f, 0.05f, rr));
            float sr = 1f + (shape.Radial - 1f) * spool;
            float near = 1f - Smooth(0.06f, 0.07f, rr);
            float sy = q.y > SpoolRear ? 1f + (shape.Axial - 1f) * near : 1f;
            scale = new Vector2(sr, sy);
            float y = q.y > SpoolRear ? SpoolRear + (q.y - SpoolRear) * sy : q.y;
            return new Vector3(q.x * sr, y, q.z * sr);
        }

        /// <summary>The mesh's vertices through the rotor's or the body's map (in the frame <paramref name="to"/> takes
        /// them to, back by <paramref name="back"/>); normals and tangents follow the local stretch.</summary>
        private static Mesh Reshape(Mesh source, Matrix4x4 to, Matrix4x4 back, Shape shape, bool rotorFrame)
        {
            var mesh = Object.Instantiate(source);
            mesh.name = source.name + "_sized";
            var v = new List<Vector3>(source.vertexCount);
            var n = new List<Vector3>(source.vertexCount);
            var t = new List<Vector4>(source.vertexCount);
            source.GetVertices(v);
            source.GetNormals(n);
            source.GetTangents(t);
            bool normals = n.Count == v.Count, tangents = t.Count == v.Count;
            for (int i = 0; i < v.Count; i++)
            {
                var q = to.MultiplyPoint3x4(v[i]);
                Vector2 s;
                var p = rotorFrame ? Rotor(q, shape, out s) : Body(q, shape, out s);
                v[i] = back.MultiplyPoint3x4(p);
                if (normals)
                {
                    var nq = to.MultiplyVector(n[i]);
                    nq = new Vector3(nq.x / s.x, nq.y / s.y, nq.z / s.x);
                    n[i] = back.MultiplyVector(nq).normalized;
                }
                if (tangents)
                {
                    var tq = to.MultiplyVector(t[i]);
                    tq = new Vector3(tq.x * s.x, tq.y * s.y, tq.z * s.x);
                    var tb = back.MultiplyVector(tq).normalized;
                    t[i] = new Vector4(tb.x, tb.y, tb.z, t[i].w);
                }
            }
            mesh.SetVertices(v);
            if (normals) mesh.SetNormals(n);
            if (tangents) mesh.SetTangents(t);
            mesh.RecalculateBounds();
            return mesh;
        }

        /// <summary>The crank (its frame: it turns about x): the arm lengthened or shortened between the hub and the knob,
        /// the knob scaled about its middle.</summary>
        private static Mesh Crank(Mesh source, Matrix4x4 to, Shape shape)
        {
            var mesh = Object.Instantiate(source);
            mesh.name = source.name + "_sized";
            var v = new List<Vector3>(source.vertexCount);
            var n = new List<Vector3>(source.vertexCount);
            var t = new List<Vector4>(source.vertexCount);
            source.GetVertices(v);
            source.GetNormals(n);
            source.GetTangents(t);
            bool normals = n.Count == v.Count, tangents = t.Count == v.Count;
            var back = to.inverse;
            // the knob: the middle of the vertices furthest out from the axis (as Fishing.KnobCentre finds it)
            float far = 0f;
            for (int i = 0; i < v.Count; i++)
            {
                var p = to.MultiplyPoint3x4(v[i]);
                far = Mathf.Max(far, p.y * p.y + p.z * p.z);
            }
            var sum = Vector3.zero;
            int count = 0;
            for (int i = 0; i < v.Count; i++)
            {
                var p = to.MultiplyPoint3x4(v[i]);
                if (p.y * p.y + p.z * p.z >= far * 0.64f)
                {
                    sum += p;
                    count++;
                }
            }
            if (count == 0 || far < 1e-4f)
                return mesh;
            var knob = sum / count;
            var dir = new Vector3(0f, knob.y, knob.z);
            float length = dir.magnitude;
            dir /= length;
            float from = 0.3f * length, to75 = 0.75f * length;
            var shift = dir * (to75 - from) * (shape.Arm - 1f);
            var knobAt = knob + shift;
            var across = Vector3.Cross(Vector3.right, dir).normalized;
            var form = shape.KnobForm * shape.Knob;
            for (int i = 0; i < v.Count; i++)
            {
                var p = to.MultiplyPoint3x4(v[i]);
                float s = Vector3.Dot(p, dir);
                bool stretched = s > from && s < to75;
                var q = p + dir * (Mathf.Clamp(s, from, to75) - from) * (shape.Arm - 1f);
                float k = Smooth(0.62f * length, 0.78f * length, s);
                var d = q - knobAt;
                var formed = dir * Vector3.Dot(d, dir) * form.x + across * Vector3.Dot(d, across) * form.y
                    + Vector3.right * d.x * form.z;
                q += (formed - d) * k;
                v[i] = back.MultiplyPoint3x4(q);
                if (k > 0f && normals)
                {
                    // a scaled knob's normals: through the inverse scale
                    var nq = to.MultiplyVector(n[i]);
                    var nf = dir * Vector3.Dot(nq, dir) / form.x + across * Vector3.Dot(nq, across) / form.y
                        + Vector3.right * nq.x / form.z;
                    n[i] = back.MultiplyVector(Vector3.Lerp(nq, nf.normalized, k)).normalized;
                }
                if (stretched && normals)
                {
                    var nq = to.MultiplyVector(n[i]);
                    float along = Vector3.Dot(nq, dir);
                    n[i] = back.MultiplyVector(nq - dir * along + dir * (along / shape.Arm)).normalized;
                }
                if (stretched && tangents)
                {
                    var tq = to.MultiplyVector(t[i]);
                    float along = Vector3.Dot(tq, dir);
                    var tb = back.MultiplyVector(tq - dir * along + dir * (along * shape.Arm)).normalized;
                    t[i] = new Vector4(tb.x, tb.y, tb.z, t[i].w);
                }
            }
            mesh.SetVertices(v);
            if (normals) mesh.SetNormals(n);
            if (tangents) mesh.SetTangents(t);
            mesh.RecalculateBounds();
            return mesh;
        }

        /// <summary>The reshaped meshes of one model copy: freed with it.</summary>
        internal sealed class OwnedMeshes : MonoBehaviour
        {
            public readonly List<Mesh> Meshes = new();

            private void OnDestroy()
            {
                foreach (var m in Meshes)
                    if (m != null)
                        Destroy(m);
            }
        }
    }
}

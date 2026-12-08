using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// Closes the gaps a Meshy reel shows once its parts move (meshy_rod_split.py cuts one welded mesh into Body, Rotor,
    /// Bail and Crank, each triangle going whole to one side, so every cut is a saw-tooth edge with nothing behind it):
    /// <list type="bullet">
    /// <item>the rotor's rear rim and the crank's hub at the body: a still copy of the moving part's cut band, sunk
    /// 0.4 mm along its normals, stays where the part was modelled, so when the part turns the teeth of the two edges
    /// never leave a hole between them;</item>
    /// <item>the spool's skirt: a dark tube behind the wound line, as long as the spool's stroke, so a spool pushed
    /// forwards does not open a slot between the line and the rotor's cup (it slides inside the cup when the spool is
    /// back, like a real spool's skirt over its rotor).</item>
    /// </list>
    /// Runs after ReelSizes.Apply, on the reshaped meshes; the meshes go with the model (ReelSizes.OwnedMeshes).
    /// </summary>
    internal static class ReelSeams
    {
        /// <summary>How far the still copies sink below the moving part's surface (m).</summary>
        private const float Sink = 0.0004f;

        /// <summary>The cut band copied: this far from the cut (m).</summary>
        private const float Band = 0.004f;

        public static void Seal(Transform model, Transform? spoolLine, float stroke)
        {
            Transform? rotorPivot = null, crankPivot = null, bailPivot = null, body = null;
            foreach (var t in model.GetComponentsInChildren<Transform>(true))
                switch (t.name)
                {
                    case "RotorPivot": rotorPivot = t; break;
                    case "CrankPivot": crankPivot = t; break;
                    case "BailPivot": bailPivot = t; break;
                    case "Body": body ??= t; break;
                }
            var owned = model.GetComponent<ReelSizes.OwnedMeshes>() ?? model.gameObject.AddComponent<ReelSizes.OwnedMeshes>();
            int made = 0;
            if (rotorPivot != null)
                made += RotorSeam(rotorPivot, bailPivot, owned);
            if (crankPivot != null && body != null)
                made += CrankSeam(crankPivot, body, owned);
            if (spoolLine != null && stroke > 0f)
                made += Skirt(spoolLine, stroke, owned);
            Debug.Log($"REEL seams {model.name}: {made} triangles behind the moving parts' cuts");
        }

        // ---------------------------------------------------------------- the rotor's rear rim

        private static int RotorSeam(Transform pivot, Transform? bailPivot, ReelSizes.OwnedMeshes owned)
        {
            // the rotor's rearmost point near its axis: the cut against the body
            float rear = float.MaxValue;
            var parts = new List<(MeshFilter Filter, Matrix4x4 ToPivot)>();
            foreach (var mf in pivot.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.sharedMesh is not { isReadable: true } mesh || bailPivot != null && Under(mf.transform, bailPivot))
                    continue;
                var m = pivot.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                parts.Add((mf, m));
                foreach (var v in mesh.vertices)
                {
                    var p = m.MultiplyPoint3x4(v);
                    if (p.x * p.x + p.z * p.z < 0.05f * 0.05f)
                        rear = Mathf.Min(rear, p.y);
                }
            }
            if (rear == float.MaxValue)
                return 0;
            int count = 0;
            foreach (var (mf, m) in parts)
                count += Copy(mf, m, pivot, "RotorSeam", owned, p => p.y < rear + Band);
            return count;
        }

        // ---------------------------------------------------------------- the crank's hub

        private static int CrankSeam(Transform pivot, Transform body, ReelSizes.OwnedMeshes owned)
        {
            // the hub: the crank's vertices within 8 mm of its axis (x); the end of it that meets the body
            const float hub = 0.008f;
            float xa = float.MaxValue, xb = float.MinValue;
            var parts = new List<(MeshFilter Filter, Matrix4x4 ToPivot)>();
            foreach (var mf in pivot.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.sharedMesh is not { isReadable: true } mesh)
                    continue;
                var m = pivot.worldToLocalMatrix * mf.transform.localToWorldMatrix;
                parts.Add((mf, m));
                foreach (var v in mesh.vertices)
                {
                    var p = m.MultiplyPoint3x4(v);
                    if (p.y * p.y + p.z * p.z < hub * hub)
                    {
                        xa = Mathf.Min(xa, p.x);
                        xb = Mathf.Max(xb, p.x);
                    }
                }
            }
            if (xa > xb || body.GetComponent<MeshFilter>() is not { sharedMesh: { isReadable: true } bodyMesh })
                return 0;
            var toPivot = pivot.worldToLocalMatrix * body.localToWorldMatrix;
            int nearA = 0, nearB = 0;
            var verts = bodyMesh.vertices;
            for (int i = 0; i < verts.Length; i += 3)
            {
                var p = toPivot.MultiplyPoint3x4(verts[i]);
                if (p.y * p.y + p.z * p.z > 0.012f * 0.012f)
                    continue;
                if (Mathf.Abs(p.x - xa) < Band) nearA++;
                if (Mathf.Abs(p.x - xb) < Band) nearB++;
            }
            if (nearA == 0 && nearB == 0)
                return 0;
            float end = nearA >= nearB ? xa : xb;
            int count = 0;
            foreach (var (mf, m) in parts)
                count += Copy(mf, m, pivot, "CrankSeam", owned, p => p.y * p.y + p.z * p.z < hub * hub && Mathf.Abs(p.x - end) < Band);
            return count;
        }

        /// <summary>
        /// A still copy of the triangles of <paramref name="mf"/> whose three corners pass <paramref name="inBand"/>
        /// (the part's pivot frame), sunk along their normals, on a node beside the pivot where the part was modelled.
        /// </summary>
        private static int Copy(MeshFilter mf, Matrix4x4 toPivot, Transform pivot, string name, ReelSizes.OwnedMeshes owned,
            System.Func<Vector3, bool> inBand)
        {
            var mesh = mf.sharedMesh;
            var verts = mesh.vertices;
            var normals = mesh.normals;
            var uv = mesh.uv;
            var tangents = mesh.tangents;
            bool hasN = normals.Length == verts.Length, hasUv = uv.Length == verts.Length, hasT = tangents.Length == verts.Length;
            var inside = new bool[verts.Length];
            var at = new Vector3[verts.Length];
            for (int i = 0; i < verts.Length; i++)
            {
                at[i] = toPivot.MultiplyPoint3x4(verts[i]);
                inside[i] = inBand(at[i]);
            }
            var map = new Dictionary<int, int>();
            var v = new List<Vector3>();
            var n = new List<Vector3>();
            var u = new List<Vector2>();
            var tg = new List<Vector4>();
            var subs = new List<List<int>>();
            int count = 0;
            for (int s = 0; s < mesh.subMeshCount; s++)
            {
                var tri = mesh.GetTriangles(s);
                var kept = new List<int>();
                for (int t = 0; t + 2 < tri.Length; t += 3)
                {
                    if (!inside[tri[t]] || !inside[tri[t + 1]] || !inside[tri[t + 2]])
                        continue;
                    for (int k = 0; k < 3; k++)
                    {
                        int i = tri[t + k];
                        if (!map.TryGetValue(i, out int j))
                        {
                            j = v.Count;
                            map[i] = j;
                            var normal = hasN ? toPivot.MultiplyVector(normals[i]).normalized : Vector3.zero;
                            v.Add(at[i] - normal * Sink);
                            n.Add(normal);
                            if (hasUv) u.Add(uv[i]);
                            if (hasT)
                            {
                                var d = toPivot.MultiplyVector(tangents[i]).normalized;
                                tg.Add(new Vector4(d.x, d.y, d.z, tangents[i].w));
                            }
                        }
                        kept.Add(j);
                    }
                    count++;
                }
                subs.Add(kept);
            }
            if (count == 0)
                return 0;
            var copy = new Mesh { name = name, indexFormat = v.Count > 65000 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16 };
            copy.SetVertices(v);
            if (hasN) copy.SetNormals(n);
            if (hasUv) copy.SetUVs(0, u);
            if (hasT) copy.SetTangents(tg);
            copy.subMeshCount = subs.Count;
            for (int s = 0; s < subs.Count; s++)
                copy.SetTriangles(subs[s], s);
            copy.RecalculateBounds();
            owned.Meshes.Add(copy);
            var go = new GameObject(name);
            go.transform.SetParent(pivot.parent, false);
            go.transform.localPosition = pivot.localPosition;
            go.transform.localRotation = pivot.localRotation;
            go.transform.localScale = pivot.localScale;
            go.layer = mf.gameObject.layer;
            go.AddComponent<MeshFilter>().sharedMesh = copy;
            var r = go.AddComponent<MeshRenderer>();
            var source = mf.GetComponent<MeshRenderer>();
            r.sharedMaterials = source != null ? source.sharedMaterials : new Material[0];
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return count;
        }

        // ---------------------------------------------------------------- the spool's skirt

        private static int Skirt(Transform spoolLine, float stroke, ReelSizes.OwnedMeshes owned)
        {
            if (spoolLine.Find("Shell") is not { } shell || shell.GetComponent<MeshFilter>() is not { sharedMesh: { } line })
                return 0;
            var b = line.bounds;
            float radius = Mathf.Max(b.extents.x, b.extents.z) * 0.98f;
            // from behind the stroke's reach to just under the line's rounded rear edge
            float y1 = b.min.y + 0.0008f, y0 = b.min.y - stroke - 0.0025f;
            const int sides = 64;
            var v = new List<Vector3>();
            var n = new List<Vector3>();
            var t = new List<int>();
            // the tube
            for (int i = 0; i <= 1; i++)
                for (int j = 0; j <= sides; j++)
                {
                    float a = j / (float)sides * Mathf.PI * 2f;
                    var dir = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                    v.Add(dir * radius + Vector3.up * (i == 0 ? y0 : y1));
                    n.Add(dir);
                }
            int w = sides + 1;
            for (int j = 0; j < sides; j++)
            {
                t.Add(j); t.Add(j + w); t.Add(j + 1);
                t.Add(j + 1); t.Add(j + w); t.Add(j + w + 1);
            }
            // its rear wall, facing back into the rotor
            int ring = v.Count;
            for (int i = 0; i <= 1; i++)
                for (int j = 0; j <= sides; j++)
                {
                    float a = j / (float)sides * Mathf.PI * 2f;
                    var dir = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                    v.Add(dir * (i == 0 ? radius : radius * 0.35f) + Vector3.up * y0);
                    n.Add(Vector3.down);
                }
            for (int j = 0; j < sides; j++)
            {
                int a = ring + j;
                t.Add(a); t.Add(a + w); t.Add(a + 1);
                t.Add(a + 1); t.Add(a + w); t.Add(a + w + 1);
            }
            TackleLook.FaceOut(v, n, t);
            var mesh = new Mesh { name = "SpoolSkirt" };
            mesh.SetVertices(v);
            mesh.SetNormals(n);
            mesh.SetTriangles(t, 0);
            mesh.RecalculateBounds();
            owned.Meshes.Add(mesh);
            var go = new GameObject("SpoolSkirt");
            // beside the wound line (which shrinks as line goes out), on the spool's mover
            go.transform.SetParent(spoolLine.parent, false);
            go.transform.localPosition = spoolLine.localPosition;
            go.transform.localRotation = spoolLine.localRotation;
            go.layer = spoolLine.gameObject.layer;
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = TackleLook.Proc(0, new Color(0.035f, 0.036f, 0.04f), 0.5f, 0.55f, 0.2f);
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            return t.Count / 3;
        }

        private static bool Under(Transform t, Transform ancestor)
        {
            for (var p = t; p != null; p = p.parent)
                if (p == ancestor)
                    return true;
            return false;
        }
    }
}

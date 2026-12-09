using System.Collections.Generic;
using FishingSim.Data;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The rods' and reels' looks on the user's Meshy models (2026-11-29, the user: hyper-realistic tackle, true guides,
    /// a natural colour per rod). A rod's sections lose the model's guides (Meshy fused them into thick, warped lumps)
    /// and its painted blank: the blank is drawn by FS/Tackle in the rod's own finish (RodData.BlankColor/BlankFinish,
    /// a coloured quiver tip by TipColor) and real guides are built where the model had them, on the same side, sized
    /// like a real rod's (a high stripper, then smaller and lower to the tip-top): a polished frame, a silicon-carbide
    /// ring, legs and feet, and thread whippings (WhipColor) under epoxy. The handle and the reels keep their 4K pictures
    /// on FS/TackleTex, which adds the close-up detail (cork, foam, metal, paint). Line markers go to each ring's middle.
    /// </summary>
    internal static class TackleLook
    {
        /// <summary>The guides under a section's model, kept at real size whatever the section's length (k).</summary>
        internal sealed class GuideMount : MonoBehaviour
        {
            public float[] Y = System.Array.Empty<float>();
        }

        private sealed class SegmentShape
        {
            public Mesh Blank = null!;
            public readonly List<(float Y, Vector2 Side, float Y0, float Y1)> Guides = new();   // ring's y, side, footprint
            public float[] BinRadius = System.Array.Empty<float>(), BinOuter = System.Array.Empty<float>();
            public float BinMin, TopY;

            public float OuterAt(float y)
            {
                if (BinOuter.Length == 0) return RadiusAt(y);
                int i = Mathf.Clamp(Mathf.RoundToInt((y - BinMin) / Bin), 0, BinOuter.Length - 1);
                return BinOuter[i];
            }

            public float RadiusAt(float y)
            {
                if (BinRadius.Length == 0) return 0.004f;
                int i = Mathf.Clamp(Mathf.RoundToInt((y - BinMin) / Bin), 0, BinRadius.Length - 1);
                return BinRadius[i];
            }
        }

        private const float Bin = 0.01f;
        private static readonly Dictionary<string, SegmentShape?> Shapes = new();
        private static readonly Dictionary<string, Material> ProcMaterials = new();
        private static readonly Dictionary<(Material, Color), Material> TexMaterials = new();
        private static readonly Dictionary<string, Mesh> GuideMeshes = new();

        // ---------------------------------------------------------------- materials

        /// <summary>A FS/Tackle material (cached by its settings).</summary>
        public static Material Proc(int mode, Color colour, float smooth, float metal, float coat,
            Color? tip = null, float tipFrom = 1000f, float pitch = 0.0005f, bool braid = false, bool fluoro = false)
        {
            var t = tip ?? Color.white;
            string key = $"{mode}|{colour}|{smooth:0.00}|{metal:0.00}|{coat:0.00}|{t}|{tipFrom:0.000}|{pitch:0.000000}|{braid}|{fluoro}";
            if (ProcMaterials.TryGetValue(key, out var m) && m != null)
                return m;
            m = HdLook.Ready(new Material(Materials.Find("FS/Tackle")) { name = "Tackle" + mode });
            m.SetColor("_Color", colour);
            m.SetColor("_Color2", t);
            m.SetFloat("_Mode", mode);
            m.SetFloat("_TipFrom", tipFrom);
            m.SetFloat("_Smooth", smooth);
            m.SetFloat("_Metal", metal);
            m.SetFloat("_Coat", coat);
            m.SetFloat("_Pitch", pitch);
            m.SetFloat("_Braid", braid ? 1f : fluoro ? 2f : 0f);   // mode 10: the line kind (0 mono, 1 braid, 2 fluoro)
            return ProcMaterials[key] = m;
        }

        /// <summary>The finish of a blank: mode, smoothness, metallic, clear coat.</summary>
        public static (int Mode, float Smooth, float Metal, float Coat) Finish(int finish) => finish switch
        {
            // toned down at the user's request (too glossy): satin rather than mirror lacquers
            1 => (1, 0.24f, 0f, 0f),          // matt carbon
            2 => (2, 0.46f, 0.2f, 0.4f),      // metallic flake under lacquer
            3 => (3, 0.42f, 0f, 0f),          // unsanded carbon
            4 => (4, 0.42f, 0f, 0.3f),        // varnished ash
            5 => (5, 0.46f, 0f, 0.3f),        // fibreglass
            6 => (6, 0.46f, 0f, 0.3f),        // woven 3K carbon, satin
            _ => (0, 0.52f, 0f, 0.4f),        // gloss lacquer
        };

        /// <summary>Swaps a model's glTF materials for FS/TackleTex on the same pictures, multiplied by the tint.</summary>
        public static void DressTextured(GameObject model, Color tint)
        {
            foreach (var r in model.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < mats.Length; i++)
                {
                    var src = mats[i];
                    if (src == null || src.shader.name.StartsWith("FS/"))
                        continue;
                    if (!TexMaterials.TryGetValue((src, tint), out var m) || m == null)
                    {
                        m = HdLook.Ready(new Material(Materials.Find("FS/TackleTex")) { name = src.name + " (tackle)" });
                        Texture? Tex(params string[] names)
                        {
                            foreach (var n in names)
                                if (src.HasProperty(n) && src.GetTexture(n) is { } t)
                                    return t;
                            return null;
                        }
                        float F(float fallback, params string[] names)
                        {
                            foreach (var n in names)
                                if (src.HasProperty(n))
                                    return src.GetFloat(n);
                            return fallback;
                        }
                        Color baseColour = Color.white;
                        foreach (var n in new[] { "baseColorFactor", "_BaseColor", "_Color" })
                            if (src.HasProperty(n)) { baseColour = src.GetColor(n); break; }
                        if (Tex("baseColorTexture", "_BaseMap", "_MainTex") is { } albedo)
                        {
                            m.SetTexture("_MainTex", albedo);
                            foreach (var n in new[] { "baseColorTexture", "_BaseMap", "_MainTex" })
                                if (src.HasProperty(n + "_ST")) { m.SetVector("_MainTex_ST", src.GetVector(n + "_ST")); break; }
                        }
                        if (Tex("normalTexture", "_BumpMap") is { } normal)
                        {
                            m.SetTexture("_BumpMap", normal);
                            m.SetFloat("_BumpScale", F(1f, "normalTexture_scale", "_BumpScale"));
                        }
                        var mr = Tex("metallicRoughnessTexture", "_MetallicGlossMap");
                        if (mr != null)
                            m.SetTexture("_MRMap", mr);
                        m.SetFloat("_MetalF", F(mr != null ? 1f : 0f, "metallicFactor", "_Metallic"));
                        m.SetFloat("_RoughF", F(mr != null ? 1f : 0.5f, "roughnessFactor", "_Roughness"));
                        m.SetColor("_Color", baseColour * tint);
                        TexMaterials[(src, tint)] = m;
                    }
                    mats[i] = m;
                    changed = true;
                }
                if (changed)
                    r.sharedMaterials = mats;
            }
        }

        // ---------------------------------------------------------------- rods

        /// <summary>The look of the rod's guides and blank for this kind of rod: guide size factor.</summary>
        private static float GuideScale(RodKind kind) => kind switch
        {
            RodKind.Carp => 1.3f,
            RodKind.Bottom => 1.05f,
            RodKind.Float => 0.8f,
            _ => 1f,
        };

        /// <summary>
        /// Dresses a freshly spawned rod model (its Seg0..Seg9 and Handle still in the model): the sections' blank
        /// without the model's guides in the rod's finish, built guides and a tip-top, the handle on FS/TackleTex.
        /// Returns the ring markers (stripper first, the tip-top last), children of the sections, or null when the model
        /// could not be read (the caller then keeps the model's own look and guides).
        /// </summary>
        public static List<Transform>? DressRod(GameObject model, string id, RodData? rod)
        {
            var kind = rod?.Kind ?? RodKind.Float;
            var blankColour = rod != null ? Lin(rod.BlankColor) : new Color(0.03f, 0.03f, 0.035f);
            var whip = rod != null ? Lin(rod.WhipColor) : new Color(0.5f, 0.5f, 0.52f);
            int finishId = rod?.BlankFinish ?? 0;
            var (mode, smooth, metal, coat) = Finish(finishId);
            bool tip = rod != null && rod.TipColor.A > 0.5f;
            var tipColour = tip ? Lin(rod!.TipColor) : Color.white;
            // the guides' metal: dark gunsmoke on dark blanks, polished steel on light ones (wood, glass)
            bool light = finishId is 4 or 5 || blankColour.grayscale > 0.12f;
            var frame = Proc(7, light ? new Color(0.62f, 0.62f, 0.64f) : new Color(0.34f, 0.345f, 0.36f), 0.66f, 1f, 0f);
            var insert = Proc(8, new Color(0.075f, 0.075f, 0.08f), 0.78f, 0.3f, 0f, pitch: -1f);
            var thread = Proc(9, whip, 0.4f, 0f, 0.45f);

            var shapes = new List<SegmentShape>();
            var nodes = new List<Transform>();
            for (int i = 0; i < 10; i++)
            {
                if (ModelLibrary.Find(model.transform, $"Seg{i}") is not { } seg)
                    return null;
                var shape = ShapeOf(id, i, seg);
                if (shape == null)
                    return null;
                shapes.Add(shape);
                nodes.Add(seg);
            }
            if (ModelLibrary.Find(model.transform, "Handle") is { } handle)
                DressTextured(handle.gameObject, Color.white);

            // the guides in order from the butt, and how many: sizes go by the place in that row
            var all = new List<(int Seg, float Y, Vector2 Side, float Y0, float Y1)>();
            float lastAt = float.MinValue;
            for (int i = 0; i < 10; i++)
                foreach (var g in shapes[i].Guides)
                {
                    // a guide cut by a section's joint shows in both sections: one guide within 4 cm along the rod
                    float along = i * Fishing.SegmentLength + g.Y;
                    if (along - lastAt < 0.04f)
                        continue;
                    lastAt = along;
                    all.Add((i, g.Y, g.Side, g.Y0, g.Y1));
                }
            Vector2 side = Vector2.zero;
            foreach (var g in all) side += g.Side;
            side = side.sqrMagnitude > 1e-6f ? side.normalized : new Vector2(0f, -1f);
            float scale = GuideScale(kind);
            var rings = new List<Transform>();
            int count = all.Count;
            for (int i = 0; i < 10; i++)
            {
                var seg = nodes[i];
                var shape = shapes[i];
                // the blank: the model's own surface without its guides, in the rod's finish
                Material blank;
                if (tip && i == 9) blank = Proc(mode, tipColour, Mathf.Max(smooth, 0.45f), 0f, coat);
                else if (tip && i == 8) blank = Proc(mode, blankColour, smooth, metal, coat, tipColour, shape.BinMin + (shape.TopY - shape.BinMin) * 0.5f);
                else blank = Proc(mode, blankColour, smooth, metal, coat);
                foreach (var mf in seg.GetComponentsInChildren<MeshFilter>(true))
                    Object.Destroy(mf.gameObject == seg.gameObject ? (Object)mf.GetComponent<MeshRenderer>() : mf.gameObject);
                var blankGo = new GameObject("Blank");
                blankGo.transform.SetParent(seg, false);
                blankGo.AddComponent<MeshFilter>().sharedMesh = shape.Blank;
                var br = blankGo.AddComponent<MeshRenderer>();
                br.sharedMaterial = blank;
                br.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                if (seg.GetComponent<MeshFilter>() is { } own)
                    Object.Destroy(own);

                var mount = new GameObject("DressGuides").AddComponent<GuideMount>();
                mount.transform.SetParent(seg, false);
                var ys = new List<float>();
                int index = 0;
                foreach (var g in all)
                {
                    if (g.Seg != i) { index++; continue; }
                    float t = count > 1 ? index / (float)(count - 1) : 0f;
                    var (mesh, centre) = GuideMesh(id, i, index, t, shape.OuterAt(g.Y), side, scale, false, g.Y0 - g.Y, g.Y1 - g.Y);
                    var go = new GameObject($"Guide{index}");
                    go.transform.SetParent(mount.transform, false);
                    go.transform.localPosition = new Vector3(0f, g.Y, 0f);
                    go.AddComponent<MeshFilter>().sharedMesh = mesh;
                    var mr = go.AddComponent<MeshRenderer>();
                    mr.sharedMaterials = new[] { frame, insert, thread };
                    mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    ys.Add(g.Y);
                    var marker = new GameObject($"LineRing{index}").transform;
                    marker.SetParent(seg, false);
                    marker.localPosition = new Vector3(centre.x, g.Y, centre.z);
                    rings.Add(marker);
                    index++;
                }
                if (i == 9)
                {
                    // the tip-top on the blank's end
                    float end = shape.TopY;
                    var (mesh, centre) = GuideMesh(id, 9, -1, 1f, shape.OuterAt(end - 0.004f), side, scale, true);
                    var go = new GameObject("TipTop");
                    go.transform.SetParent(mount.transform, false);
                    go.transform.localPosition = new Vector3(0f, end, 0f);
                    go.AddComponent<MeshFilter>().sharedMesh = mesh;
                    var mr = go.AddComponent<MeshRenderer>();
                    mr.sharedMaterials = new[] { frame, insert, thread };
                    mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    ys.Add(end);
                    var marker = new GameObject("LineRingTip").transform;
                    marker.SetParent(seg, false);
                    marker.localPosition = new Vector3(centre.x, end + centre.y, centre.z);
                    rings.Add(marker);
                }
                mount.Y = ys.ToArray();
            }
            var at = new System.Text.StringBuilder();
            foreach (var g in all) at.Append($" {g.Seg}:{g.Y:0.000}");
            Debug.Log($"ROD dressed {id}: {count} guides + tip-top, finish {finishId};{at}");
            return rings;
        }

        /// <summary>Turns every triangle to face the way its vertices' normals point (Unity: clockwise from the front).</summary>
        internal static void FaceOut(List<Vector3> v, List<Vector3> n, List<int> t)
        {
            for (int i = 0; i + 2 < t.Count; i += 3)
            {
                var face = Vector3.Cross(v[t[i + 1]] - v[t[i]], v[t[i + 2]] - v[t[i]]);
                if (Vector3.Dot(face, n[t[i]] + n[t[i + 1]] + n[t[i + 2]]) < 0f)
                    (t[i + 1], t[i + 2]) = (t[i + 2], t[i + 1]);
            }
        }

        /// <summary>Keeps a section's guides at real size when the section is stretched along the blank by k.</summary>
        public static void FitLength(Transform segModel, float section, bool tip)
        {
            var mount = segModel.GetComponentInChildren<GuideMount>(true);
            float source = tip && mount != null && mount.Y.Length > 0 ? mount.Y[^1] : Fishing.SegmentLength;
            float k = section / Mathf.Max(source, 0.001f);
            segModel.localScale = new Vector3(1f, k, 1f);
            if (mount == null || k < 1e-4f)
                return;
            var t = mount.transform;
            t.localScale = new Vector3(1f, 1f / k, 1f);
            int n = 0;
            foreach (Transform c in t)
                if (n < mount.Y.Length)
                    c.localPosition = new Vector3(0f, mount.Y[n++] * k, 0f);
        }

        private static Color Lin(Compat.Color c) => new Color(c.R, c.G, c.B).linear;

        /// <summary>
        /// A section read once per model: its blank radius along y (1 cm bins, the lower quarter of the vertices'
        /// distances from the axis), the guides (clusters of vertices well off the blank: their y and side) and the
        /// blank's mesh with every triangle that touches a guide left out.
        /// </summary>
        private static SegmentShape? ShapeOf(string id, int index, Transform seg)
        {
            string key = id + "#" + index;
            if (Shapes.TryGetValue(key, out var done))
                return done;
            var verts = new List<Vector3>();
            var normals = new List<Vector3>();
            var uvs = new List<Vector2>();
            var tris = new List<int>();
            var toSeg = seg.worldToLocalMatrix;
            foreach (var mf in seg.GetComponentsInChildren<MeshFilter>(true))
            {
                var mesh = mf.sharedMesh;
                if (mesh == null || !mesh.isReadable)
                    continue;
                var m = toSeg * mf.transform.localToWorldMatrix;
                int baseIndex = verts.Count;
                var v = mesh.vertices;
                var n = mesh.normals;
                var uv = mesh.uv;
                for (int i = 0; i < v.Length; i++)
                {
                    verts.Add(m.MultiplyPoint3x4(v[i]));
                    normals.Add(n.Length == v.Length ? m.MultiplyVector(n[i]).normalized : Vector3.up);
                    uvs.Add(uv.Length == v.Length ? uv[i] : Vector2.zero);
                }
                for (int s = 0; s < mesh.subMeshCount; s++)
                    foreach (int t in mesh.GetTriangles(s))
                        tris.Add(baseIndex + t);
            }
            if (verts.Count < 30)
            {
                Shapes[key] = null;
                return null;
            }
            float yMin = float.MaxValue, yMax = float.MinValue;
            foreach (var p in verts) { yMin = Mathf.Min(yMin, p.y); yMax = Mathf.Max(yMax, p.y); }
            int bins = Mathf.Max(1, Mathf.CeilToInt((yMax - yMin) / Bin) + 1);
            var perBin = new List<float>[bins];
            for (int b = 0; b < bins; b++) perBin[b] = new List<float>();
            var radius = new float[verts.Count];
            for (int i = 0; i < verts.Count; i++)
            {
                radius[i] = new Vector2(verts[i].x, verts[i].z).magnitude;
                perBin[Mathf.Clamp(Mathf.RoundToInt((verts[i].y - yMin) / Bin), 0, bins - 1)].Add(radius[i]);
            }
            var binR = new float[bins];
            for (int b = 0; b < bins; b++)
            {
                var l = perBin[b];
                if (l.Count == 0) { binR[b] = -1f; continue; }
                l.Sort();
                binR[b] = l[(int)(l.Count * 0.25f)];
            }
            // empty bins and bins a guide's foot crowds: the smaller of the neighbours
            for (int b = 0; b < bins; b++)
            {
                float best = binR[b] < 0f ? float.MaxValue : binR[b];
                for (int d = -2; d <= 2; d++)
                {
                    int o = b + d;
                    if (o >= 0 && o < bins && binR[o] > 0f) best = Mathf.Min(best, binR[o] * (1f + 0.02f * Mathf.Abs(d)));
                }
                binR[b] = best == float.MaxValue ? 0.004f : best;
            }
            var shape = new SegmentShape { BinRadius = binR, BinMin = yMin, TopY = yMax };
            // off the blank: more than a third beyond its radius and 1.2 mm out
            var off = new bool[verts.Count];
            var guideIdx = new List<int>();
            for (int i = 0; i < verts.Count; i++)
            {
                float rb = shape.RadiusAt(verts[i].y);
                if (radius[i] > rb * 1.35f + 0.0012f)
                {
                    off[i] = true;
                    guideIdx.Add(i);
                }
            }
            // the blank's radius from the vertices on it: the median (its surface) and the 90th percentile (its outer
            // skin, for the whippings to lie on)
            var on = new List<float>[bins];
            for (int b = 0; b < bins; b++) on[b] = new List<float>();
            for (int i = 0; i < verts.Count; i++)
                if (!off[i])
                    on[Mathf.Clamp(Mathf.RoundToInt((verts[i].y - yMin) / Bin), 0, bins - 1)].Add(radius[i]);
            var med = new float[bins];
            var outer = new float[bins];
            for (int b = 0; b < bins; b++)
            {
                if (on[b].Count < 4) { med[b] = binR[b] * 1.1f; outer[b] = binR[b] * 1.25f; continue; }
                on[b].Sort();
                med[b] = on[b][on[b].Count / 2];
                outer[b] = on[b][(int)(on[b].Count * 0.9f)];
            }
            shape.BinRadius = med;
            shape.BinOuter = outer;
            // the guides: runs along y with no gap over 8 mm, each with enough vertices; a run at the very end of the last
            // section is the model's tip-top (replaced by the built one)
            guideIdx.Sort((a, b) => verts[a].y.CompareTo(verts[b].y));
            int start = 0;
            for (int i = 1; i <= guideIdx.Count; i++)
            {
                if (i < guideIdx.Count && verts[guideIdx[i]].y - verts[guideIdx[i - 1]].y < 0.008f)
                    continue;
                if (i - start >= 12)
                {
                    float far = 0f;
                    for (int j = start; j < i; j++) far = Mathf.Max(far, radius[guideIdx[j]]);
                    float y = 0f, w = 0f;
                    Vector2 dir = Vector2.zero;
                    for (int j = start; j < i; j++)
                    {
                        var p = verts[guideIdx[j]];
                        if (radius[guideIdx[j]] < far * 0.6f) continue;
                        y += p.y; w++;
                        dir += new Vector2(p.x, p.z);
                    }
                    if (w > 0)
                    {
                        y /= w;
                        float f0 = verts[guideIdx[start]].y, f1 = verts[guideIdx[i - 1]].y;
                        bool tipTop = index == 9 && yMax - y < 0.02f;
                        if (!tipTop && far > shape.RadiusAt(y) + 0.003f)
                        {
                            // a guide's legs and its ring can read as two runs: one guide within 4 cm
                            int last = shape.Guides.Count - 1;
                            if (last >= 0 && y - shape.Guides[last].Y < 0.04f)
                            {
                                var g = shape.Guides[last];
                                shape.Guides[last] = ((g.Y + y) * 0.5f, (g.Side + dir.normalized).normalized, Mathf.Min(g.Y0, f0), Mathf.Max(g.Y1, f1));
                            }
                            else
                                shape.Guides.Add((y, dir.sqrMagnitude > 1e-10f ? dir.normalized : Vector2.zero, f0, f1));
                        }
                    }
                }
                start = i;
            }
            // the blank without the guides: every guide vertex pressed back onto the blank's surface where it stands
            // (dropping them left holes where Meshy fused the feet into the blank)
            for (int i = 0; i < verts.Count; i++)
                if (off[i])
                {
                    var p = verts[i];
                    var d = new Vector2(p.x, p.z);
                    float rb = shape.RadiusAt(p.y) * 0.97f;
                    d = d.sqrMagnitude > 1e-12f ? d.normalized * rb : new Vector2(rb, 0f);
                    verts[i] = new Vector3(d.x, p.y, d.y);
                    normals[i] = new Vector3(d.x, 0f, d.y).normalized;
                }
            var keep = tris;
            var blank = new Mesh { name = $"Blank{index}", indexFormat = verts.Count > 65000 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16 };
            blank.SetVertices(verts);
            blank.SetNormals(normals);
            blank.SetUVs(0, uvs);
            blank.SetTriangles(keep, 0);
            blank.RecalculateBounds();
            shape.Blank = blank;
            Shapes[key] = shape;
            return shape;
        }

        // ---------------------------------------------------------------- guide meshes

        private sealed class Kit
        {
            public readonly List<Vector3> V = new(), N = new();
            public readonly List<int>[] T = { new(), new(), new() };

            /// <summary>A ring round <paramref name="c"/> in the plane of e1, e2: tube radius r, ring radius R.</summary>
            public void Torus(int sub, Vector3 c, Vector3 e1, Vector3 e2, float R, float r, int seg = 28, int sides = 10)
            {
                var axis = Vector3.Cross(e1, e2).normalized;
                int b0 = V.Count;
                for (int i = 0; i <= seg; i++)
                {
                    float a = i / (float)seg * Mathf.PI * 2f;
                    var radial = e1 * Mathf.Cos(a) + e2 * Mathf.Sin(a);
                    for (int j = 0; j <= sides; j++)
                    {
                        float b = j / (float)sides * Mathf.PI * 2f;
                        var n = radial * Mathf.Cos(b) + axis * Mathf.Sin(b);
                        V.Add(c + radial * R + n * r);
                        N.Add(n);
                    }
                }
                Grid(sub, b0, seg, sides);
            }

            /// <summary>A tube from a to b (radius ra at a, rb at b).</summary>
            public void Tube(int sub, Vector3 a, Vector3 b, float ra, float rb, int sides = 8)
            {
                var d = b - a;
                if (d.sqrMagnitude < 1e-12f) return;
                var dir = d.normalized;
                var e1 = Vector3.Cross(dir, Mathf.Abs(dir.y) < 0.9f ? Vector3.up : Vector3.right).normalized;
                var e2 = Vector3.Cross(dir, e1);
                int b0 = V.Count;
                for (int i = 0; i <= 1; i++)
                    for (int j = 0; j <= sides; j++)
                    {
                        float ang = j / (float)sides * Mathf.PI * 2f;
                        var n = e1 * Mathf.Cos(ang) + e2 * Mathf.Sin(ang);
                        V.Add((i == 0 ? a : b) + n * (i == 0 ? ra : rb));
                        N.Add(n);
                    }
                Grid(sub, b0, 1, sides);
            }

            /// <summary>A sleeve round the blank's axis from y0 to y1 (radius r), its ends rounded off.</summary>
            public void Sleeve(int sub, float y0, float y1, float r, int sides = 20)
            {
                int b0 = V.Count;
                const int rings = 6;
                for (int i = 0; i <= rings; i++)
                {
                    float t = i / (float)rings;
                    float y = Mathf.Lerp(y0, y1, t);
                    float edge = Mathf.Min(t, 1f - t) * rings;
                    float rr = r * (edge >= 1f ? 1f : 0.985f + 0.015f * edge);
                    for (int j = 0; j <= sides; j++)
                    {
                        float a = j / (float)sides * Mathf.PI * 2f;
                        var n = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                        V.Add(n * rr + Vector3.up * y);
                        N.Add(n);
                    }
                }
                Grid(sub, b0, rings, sides);
            }

            private void Grid(int sub, int b0, int rows, int cols)
            {
                int w = cols + 1;
                for (int i = 0; i < rows; i++)
                    for (int j = 0; j < cols; j++)
                    {
                        int a = b0 + i * w + j, b = a + 1, c = a + w, d = c + 1;
                        // Unity: clockwise seen from the front (outside)
                        T[sub].Add(a); T[sub].Add(b); T[sub].Add(c);
                        T[sub].Add(b); T[sub].Add(d); T[sub].Add(c);
                    }
            }

            public Mesh ToMesh(string name)
            {
                var m = new Mesh { name = name };
                m.SetVertices(V);
                m.SetNormals(N);
                m.subMeshCount = 3;
                for (int s = 0; s < 3; s++)
                {
                    FaceOut(V, N, T[s]);
                    m.SetTriangles(T[s], s);
                }
                m.RecalculateBounds();
                return m;
            }
        }

        /// <summary>
        /// One guide in its own frame (the blank's axis = +Y through the origin, the ring's plane at y 0), and the ring's
        /// middle. t = the guide's place from the stripper (0) to the last before the tip (1). Submeshes: frame metal,
        /// ceramic ring, whipping.
        /// </summary>
        private static (Mesh Mesh, Vector3 Centre) GuideMesh(string id, int seg, int index, float t, float blankR, Vector2 side2, float scale, bool tipTop,
            float print0 = 0f, float print1 = 0f)
        {
            var d = new Vector3(side2.x, 0f, side2.y);
            var across = Vector3.Cross(Vector3.up, d).normalized;
            float s = Mathf.Pow(Mathf.Clamp01(t), 0.55f);
            // real sizes: a stripper with a 16-25 mm ring standing ~4 cm off the blank, down to 5 mm rings 8 mm off it
            float ri = (tipTop ? 0.0023f : Mathf.Lerp(0.0085f, 0.0024f, s)) * scale;
            float rt = Mathf.Max(0.00045f, ri * 0.16f);                 // the ceramic ring's half thickness
            float rf = Mathf.Max(0.00035f, ri * 0.07f);                 // the frame's wire
            float outer = ri + 2f * rt;
            float lift = tipTop ? 0f : Mathf.Lerp(0.024f, 0.004f, s) * scale;
            float h = tipTop ? blankR + 0.0012f + outer : blankR + lift + outer;
            string key = $"{id}|{seg}|{index}|{blankR:0.00000}|{side2.x:0.000},{side2.y:0.000}|{scale:0.00}|{print0:0.0000}|{print1:0.0000}";
            var centre = d * h;
            if (tipTop)
                centre += Vector3.up * (outer + 0.0005f);
            if (GuideMeshes.TryGetValue(key, out var cached))
                return (cached, centre);

            var k = new Kit();
            var c = centre;
            // the ceramic ring and the frame round it, in the plane across the blank
            k.Torus(1, c, d, across, ri + rt, rt);
            k.Torus(0, c, d, across, outer + rf, rf * 1.05f, 28, 8);
            float footR = 0.00055f;
            if (tipTop)
            {
                // a tube over the blank's end, the frame brazed onto it
                k.Sleeve(0, -0.009f, 0.0006f, blankR + 0.0005f);
                k.Tube(0, d * (blankR + 0.0004f) + Vector3.up * 0.0002f, c - d * (outer + rf) , rf * 1.6f, rf * 1.3f);
                k.Tube(0, d * (blankR + 0.0004f) - Vector3.up * 0.004f, c - d * (outer + rf) - across * (outer * 0.5f), rf * 1.4f, rf);
                k.Tube(0, d * (blankR + 0.0004f) - Vector3.up * 0.004f, c - d * (outer + rf) + across * (outer * 0.5f), rf * 1.4f, rf);
                k.Sleeve(2, -0.016f, -0.0085f, blankR + 0.00035f);
            }
            else
            {
                bool twoLegs = t < 0.35f;
                float span = Mathf.Lerp(0.011f, 0.005f, s) * scale;           // the feet's length along the blank
                float leg = Mathf.Max(0.0005f, rf * 1.5f);
                var bottom = c - d * (outer + rf);
                var onBlank = d * (blankR + footR * 0.6f);
                if (twoLegs)
                {
                    // two legs in a V from the frame's sides to two feet before and behind the ring
                    var l = c + (-d * 0.75f + across * 0.66f).normalized * (outer + rf);
                    var r = c + (-d * 0.75f - across * 0.66f).normalized * (outer + rf);
                    k.Tube(0, l, onBlank + Vector3.up * span, leg, leg * 1.2f);
                    k.Tube(0, r, onBlank - Vector3.up * span, leg, leg * 1.2f);
                    k.Tube(0, l, onBlank - Vector3.up * span * 0.9f, leg * 0.9f, leg * 1.1f);
                    k.Tube(0, r, onBlank + Vector3.up * span * 0.9f, leg * 0.9f, leg * 1.1f);
                    k.Tube(0, onBlank + Vector3.up * span * 1.9f, onBlank + Vector3.up * span * 0.85f, footR * 0.6f, footR);
                    k.Tube(0, onBlank - Vector3.up * span * 1.9f, onBlank - Vector3.up * span * 0.85f, footR * 0.6f, footR);
                    k.Sleeve(2, span * 0.8f, span * 2.15f, blankR + 0.0003f);
                    k.Sleeve(2, -span * 2.15f, -span * 0.8f, blankR + 0.0003f);
                }
                else
                {
                    // one leg bending down to a foot on the butt side
                    var knee = onBlank + d * (lift * 0.35f) - Vector3.up * span * 0.55f;
                    k.Tube(0, bottom, knee, leg, leg * 1.15f);
                    k.Tube(0, knee, onBlank - Vector3.up * span, leg * 1.15f, footR);
                    k.Tube(0, onBlank - Vector3.up * span, onBlank - Vector3.up * span * 2.2f, footR, footR * 0.6f);
                    k.Sleeve(2, -span * 2.4f, -span * 0.7f, blankR + 0.0003f);
                }
                // where the model's own guide stood on the blank (its feet were fused into it): under thread too
                float p0 = Mathf.Max(print0, -0.014f) - 0.001f, p1 = Mathf.Min(print1, 0.014f) + 0.001f;
                if (p1 - p0 > 0.004f)
                    k.Sleeve(2, p0, p1, blankR + 0.0003f);
            }
            var mesh = k.ToMesh(tipTop ? "TipTop" : $"Guide{index}");
            GuideMeshes[key] = mesh;
            return (mesh, centre);
        }
    }
}

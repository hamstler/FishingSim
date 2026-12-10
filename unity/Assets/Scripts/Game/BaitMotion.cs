using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The bait factory's per-vertex data put to use on a bait model (BAIT_GENERATOR_SPEC.md). Every bait mesh carries a
    /// second UV set "Motion" (TEXCOORD_1, Unity's uv2): x = arc length from where the hook holds it (mm / 100), y =
    /// freedom 0..1 (0 held by the wire, 1 free).
    /// <para>Fit: the model was made on a hook of its own; the hook in use is another pattern or size. A warp along the
    /// wire (eye -> bend bottom -> point: a turn and a scale per stretch, blended between them) carries what the wire holds
    /// onto the item hook's wire; free parts follow the hold point rigidly, so a worm's hanging body keeps its real size
    /// while the stitch sits on the new wire. Normals and tangents turn with it.</para>
    /// <para>Tick: free parts sway sideways in a wave running away from the hold, growing with the distance from it (a
    /// worm's free end wriggles, an insect's legs twitch, a bread flake's loose edge flutters; a corn kernel or a boilie,
    /// freedom 0, stays still). The wave's size and pace follow the bait's freshness (BaitWear.Appeal: a fresh worm
    /// wriggles, a spent one hangs).</para>
    /// Done on the CPU on a copy of each mesh (a bait has 1-4 thousand vertices); arrays are made once, nothing is
    /// allocated per frame.
    /// </summary>
    public sealed class BaitMotion
    {
        // the sideways swing (metres) per metre from the hold, and its cap: a worm's tail 30 mm out swings ~7 mm
        private const float SwingPerMetre = 0.25f, MaxReach = 0.03f;
        private const float Hz = 0.9f, WaveMm = 25f;
        // how far a stretch of the wire may scale what it holds across the wire (the bait keeps near its real thickness)
        private const float MinScale = 0.8f, MaxScale = 1.25f;
        private const UnityEngine.Rendering.MeshUpdateFlags Quiet = UnityEngine.Rendering.MeshUpdateFlags.DontRecalculateBounds;

        private sealed class Part
        {
            public MeshFilter Filter = null!;
            public Mesh Shared = null!, Mesh = null!;
            public Vector3[] V0 = null!, N0 = null!, Rest = null!, Now = null!, NRest = null!;
            public Vector4[] T0 = null!, TRest = null!;
            public Vector2[] Motion = null!;
            public bool Moves;
        }

        private readonly Part[] _parts;
        private bool _still = true;

        private BaitMotion(Part[] parts) => _parts = parts;

        /// <summary>How many meshes of the model move.</summary>
        public int Parts
        {
            get
            {
                int n = 0;
                foreach (var p in _parts)
                    if (p.Moves)
                        n++;
                return n;
            }
        }

        /// <summary>Mean distance (mm) of the held vertices from the item hook's surface (its mesh's vertices) with the
        /// old fit (the whole model moved so its bend bottom meets the item hook's, scaled by at most a quarter) and
        /// after the last <see cref="Fit"/> (-1 when not fitted).</summary>
        public float GapBefore { get; private set; } = -1f;
        public float GapAfter { get; private set; } = -1f;

        /// <summary>
        /// The bait meshes of a model (not its own hook, "_Hook") with motion data; null when there are none (or the
        /// meshes cannot be read).
        /// </summary>
        public static BaitMotion? Of(GameObject model)
        {
            var parts = new System.Collections.Generic.List<Part>();
            var uv = new System.Collections.Generic.List<Vector2>();
            foreach (var mf in model.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.name.EndsWith("_Hook") || mf.sharedMesh is not { isReadable: true } mesh)
                    continue;
                uv.Clear();
                mesh.GetUVs(1, uv);
                if (uv.Count != mesh.vertexCount)
                    continue;
                bool free = false;
                foreach (var m in uv)
                    if (m.y > 0.01f)
                    {
                        free = true;
                        break;
                    }
                var copy = Object.Instantiate(mesh);
                copy.name = mesh.name + " (fitted)";
                if (free)
                    copy.MarkDynamic();
                // room for the swing in the bounds (set again by Fit; never recomputed per frame)
                var b = copy.bounds;
                b.Expand(2f * MaxReach * SwingPerMetre + 0.002f);
                copy.bounds = b;
                mf.sharedMesh = copy;
                var v0 = copy.vertices;
                var n0 = copy.normals;
                var t0 = copy.tangents;
                parts.Add(new Part
                {
                    Filter = mf, Shared = mesh, Mesh = copy, V0 = v0, N0 = n0, T0 = t0, Rest = (Vector3[])v0.Clone(),
                    Now = (Vector3[])v0.Clone(), NRest = (Vector3[])n0.Clone(), TRest = (Vector4[])t0.Clone(),
                    Motion = uv.ToArray(), Moves = free,
                });
            }
            return parts.Count == 0 ? null : new BaitMotion(parts.ToArray());
        }

        /// <summary>
        /// Carries the held part from the model's own hook onto the item hook. <paramref name="from"/> and
        /// <paramref name="to"/>: eye (LineAttach), bend bottom, point tip of the two hooks, <paramref name="held"/> the
        /// bait's hold point (BaitHeld), <paramref name="hookSurface"/> points on the item hook (for the
        /// <see cref="GapBefore"/>/<see cref="GapAfter"/> measure), all in <paramref name="root"/>'s space;
        /// <paramref name="oldScale"/> the old fit's scale. Null <paramref name="to"/> undoes the fit.
        /// </summary>
        public void Fit(Transform root, Vector3[]? from, Vector3[]? to, Vector3 held, Vector3[]? hookSurface = null, float oldScale = 1f)
        {
            bool warp = from is { Length: 3 } && to is { Length: 3 };
            // the stretch maps p -> b0 + q (along x s + across x s clamped): along the wire at full scale (each stretch
            // ends where the item hook's does, so the stitches lie on its wire), across it at most a quarter off (the
            // worm keeps its thickness on a much bigger or smaller hook)
            var q = new Quaternion[2];
            var s = new float[2];
            var dir = new Vector3[2];
            if (warp)
                for (int i = 0; i < 2; i++)
                {
                    Vector3 a = from![i + 1] - from[i], c = to![i + 1] - to[i];
                    q[i] = Quaternion.FromToRotation(a, c);
                    s[i] = c.magnitude / Mathf.Max(a.magnitude, 1e-6f);
                    dir[i] = a.normalized;
                }
            double gap0 = 0, gap1 = 0;
            int held0 = 0;
            Vector3 dHeld = Vector3.zero;
            Quaternion qHeld = Quaternion.identity;
            if (warp)
                Warp(from!, to!, q, s, dir, held, out dHeld, out qHeld);
            foreach (var p in _parts)
            {
                if (p.Filter == null)
                    continue;
                var toRoot = root.worldToLocalMatrix * p.Filter.transform.localToWorldMatrix;
                var back = toRoot.inverse;
                var turn = toRoot.rotation;
                var unturn = Quaternion.Inverse(turn);
                for (int v = 0; v < p.V0.Length; v++)
                {
                    if (!warp)
                    {
                        p.Rest[v] = p.V0[v];
                        if (p.N0.Length == p.V0.Length)
                            p.NRest[v] = p.N0[v];
                        if (p.T0.Length == p.V0.Length)
                            p.TRest[v] = p.T0[v];
                        continue;
                    }
                    var x = toRoot.MultiplyPoint3x4(p.V0[v]);
                    Warp(from!, to!, q, s, dir, x, out var d, out var r);
                    float f = Mathf.Clamp01(p.Motion[v].y);
                    var moved = x + Vector3.Lerp(d, dHeld, f);
                    var rot = Quaternion.Slerp(r, qHeld, f);
                    p.Rest[v] = back.MultiplyPoint3x4(moved);
                    var local = unturn * rot * turn;
                    if (p.N0.Length == p.V0.Length)
                        p.NRest[v] = local * p.N0[v];
                    if (p.T0.Length == p.V0.Length)
                    {
                        var t = local * (Vector3)p.T0[v];
                        p.TRest[v] = new Vector4(t.x, t.y, t.z, p.T0[v].w);
                    }
                    if (f < 0.05f && hookSurface is { Length: > 0 } && (v & 3) == 0)
                    {
                        gap0 += Nearest(hookSurface, to![1] + (x - from![1]) * oldScale);   // the old fit
                        gap1 += Nearest(hookSurface, moved);
                        held0++;
                    }
                }
                p.Mesh.SetVertices(p.Rest, 0, p.Rest.Length, Quiet);
                if (p.NRest.Length == p.V0.Length)
                    p.Mesh.SetNormals(p.NRest, 0, p.NRest.Length, Quiet);
                if (p.TRest.Length == p.V0.Length)
                    p.Mesh.SetTangents(p.TRest, 0, p.TRest.Length, Quiet);
                System.Array.Copy(p.Rest, p.Now, p.Rest.Length);
                p.Mesh.RecalculateBounds();
                var bb = p.Mesh.bounds;
                bb.Expand(2f * MaxReach * SwingPerMetre + 0.002f);
                p.Mesh.bounds = bb;
            }
            GapBefore = warp && held0 > 0 ? (float)(gap0 / held0) * 1000f : -1f;
            GapAfter = warp && held0 > 0 ? (float)(gap1 / held0) * 1000f : -1f;
            _still = true;
        }

        /// <summary>The warp's displacement and turn at <paramref name="x"/>: the two stretches' maps blended by how near
        /// x lies to each stretch of the model's own wire.</summary>
        private static void Warp(Vector3[] a, Vector3[] b, Quaternion[] q, float[] s, Vector3[] dir, Vector3 x, out Vector3 d, out Quaternion r)
        {
            const float Soft = 0.0015f;
            float w0 = 1f / (SegmentDistance2(a[0], a[1], x) + Soft * Soft);
            float w1 = 1f / (SegmentDistance2(a[1], a[2], x) + Soft * Soft);
            var d0 = b[0] + q[0] * Stretch(x - a[0], dir[0], s[0]) - x;
            var d1 = b[1] + q[1] * Stretch(x - a[1], dir[1], s[1]) - x;
            float k = w1 / (w0 + w1);
            d = Vector3.Lerp(d0, d1, k);
            r = Quaternion.Slerp(q[0], q[1], k);
        }

        private static Vector3 Stretch(Vector3 v, Vector3 along, float s)
        {
            var on = along * Vector3.Dot(v, along);
            return on * s + (v - on) * Mathf.Clamp(s, MinScale, MaxScale);
        }

        private static float SegmentDistance2(Vector3 a, Vector3 b, Vector3 x)
        {
            var ab = b - a;
            float t = Mathf.Clamp01(Vector3.Dot(x - a, ab) / Mathf.Max(ab.sqrMagnitude, 1e-12f));
            return (a + ab * t - x).sqrMagnitude;
        }

        private static float Nearest(Vector3[] pts, Vector3 x)
        {
            float best = float.MaxValue;
            foreach (var p in pts)
                best = Mathf.Min(best, (p - x).sqrMagnitude);
            return Mathf.Sqrt(best);
        }

        /// <summary>
        /// One frame: <paramref name="liveliness"/> 0..1 (the bait's appeal; 0 = still), <paramref name="moving"/> false
        /// puts the meshes back at rest once (out of the water, out of sight).
        /// </summary>
        public void Tick(float time, float liveliness, bool moving)
        {
            if (!moving || liveliness <= 0f)
            {
                if (_still)
                    return;
                foreach (var p in _parts)
                    if (p.Moves)
                        p.Mesh.SetVertices(p.Rest, 0, p.Rest.Length, Quiet);
                _still = true;
                return;
            }
            _still = false;
            float w = Mathf.PI * 2f * Hz * (0.6f + 0.4f * liveliness);
            float k = Mathf.PI * 2f / WaveMm;
            foreach (var part in _parts)
            {
                if (!part.Moves)
                    continue;
                var rest = part.Rest;
                var now = part.Now;
                var mo = part.Motion;
                for (int v = 0; v < rest.Length; v++)
                {
                    float free = mo[v].y;
                    if (free <= 0.01f)
                    {
                        now[v] = rest[v];
                        continue;
                    }
                    float mm = mo[v].x * 100f;
                    float amp = free * Mathf.Min(mm * 0.001f, MaxReach) * SwingPerMetre * liveliness;
                    float ph = w * time - k * mm;
                    var p = rest[v];
                    p.x += Mathf.Sin(ph) * amp;
                    p.z += 0.5f * Mathf.Sin(1.3f * ph + 1.7f) * amp;
                    now[v] = p;
                }
                part.Mesh.SetVertices(now, 0, now.Length, Quiet);
            }
        }

        /// <summary>Gives the model its shared meshes back and destroys the copies.</summary>
        public void Release()
        {
            foreach (var p in _parts)
            {
                if (p.Filter != null)
                    p.Filter.sharedMesh = p.Shared;
                if (p.Mesh != null)
                    Object.Destroy(p.Mesh);
            }
        }
    }
}

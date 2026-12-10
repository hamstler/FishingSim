using System;
using FishingSim.Data;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// Project Precision's reels in the game (ReelData.Model "factory/..."): the GLB of tools/equipment_factory
    /// cad/game_reel.py, tessellated from the exact B-rep at three levels of detail. Its nodes Body, Spool, Rotor, Bail
    /// and Crank stand at their pivots (the generator's frame in metres: +Y the spool axis forwards, +Z towards the foot,
    /// crank at -X; glTFast's x flip makes the Unity frame (-x, y, z), the crank on the angler's left), each holding
    /// &lt;Group&gt;_&lt;finish&gt;_L0..L2 meshes; the json beside it gives the pivots, the foot, the winding and the stroke.
    /// The reel is modelled at its real size (ReelData.ModelScale 1): it is not a scaled copy of another size.
    /// Assemble turns it into the pivots Fishing drives like a Meshy reel's: the rotor about its Y axis (the bail
    /// riding on it), the crank about its X axis, the spool in and out along Y with the crank, the wound line shrinking.
    /// </summary>
    public static class FactoryReel
    {
        public static bool Is(string? id) => id != null && id.StartsWith("factory/", StringComparison.Ordinal);

        [Serializable]
        internal sealed class Frame
        {
            public Pivots? pivots;
            public float[]? foot, knob, line_exit, bail_axis;
            public float bail_open_sign = -1f;
            public Winding? winding;
            public float oscillation_stroke = 0.015f, foot_length = 0.052f;
        }

        [Serializable]
        internal sealed class Pivots
        {
            public float[]? Body, Spool, Rotor, Bail, Crank;
        }

        [Serializable]
        internal sealed class Winding
        {
            public float core_radius, max_radius, start, end, taper;
        }

        /// <summary>The generator's frame to the model's (Unity's x flip, as the Meshy reels' json).</summary>
        private static Vector3 M(float[]? a) => a is { Length: 3 } ? new Vector3(-a[0], a[1], a[2]) : Vector3.zero;

        internal static Frame? FrameOf(string id) =>
            ModelLibrary.Json(id) is { } json ? JsonUtility.FromJson<Frame>(json) : null;

        internal readonly struct Rig
        {
            public readonly Transform? Rotor, Crank, Bail, SpoolMove, SpoolLine, LineExit;
            public readonly MeshRenderer? SpoolRenderer;
            public readonly Vector3 BailAxis, Knob;
            public readonly float Stroke, FootHalf, WoundRadius;
            public readonly Vector2 Band;

            public Rig(Transform? rotor, Transform? crank, Transform? bail, Transform? spoolMove, Transform? spoolLine,
                Transform? lineExit, MeshRenderer? spoolRenderer, Vector3 bailAxis, Vector3 knob, float stroke,
                float footHalf, float woundRadius, Vector2 band)
            {
                Rotor = rotor; Crank = crank; Bail = bail; SpoolMove = spoolMove; SpoolLine = spoolLine;
                LineExit = lineExit; SpoolRenderer = spoolRenderer; BailAxis = bailAxis; Knob = knob; Stroke = stroke;
                FootHalf = footHalf; WoundRadius = woundRadius; Band = band;
            }
        }

        /// <summary>Plain PBR finishes (the game's FS/Lit) by the mesh's finish name: anodised gunmetal body, rubber,
        /// satin graphite rotor, copper-anodised spool, satin crank, polished steel.</summary>
        private static Material MaterialFor(string finish)
        {
            if (Mats.TryGetValue(finish, out var m) && m != null)
                return m;
            (Color c, float metal, float smooth) = finish switch
            {
                "gunmetal" => (new Color(0.16f, 0.165f, 0.18f), 1f, 0.62f),
                "rubber" => (new Color(0.05f, 0.05f, 0.055f), 0f, 0.32f),
                "graphite" => (new Color(0.07f, 0.072f, 0.078f), 0.2f, 0.5f),
                "copper" => (new Color(0.56f, 0.24f, 0.12f), 1f, 0.66f),
                "satin" => (new Color(0.62f, 0.63f, 0.65f), 1f, 0.7f),
                _ => (new Color(0.8f, 0.8f, 0.82f), 1f, 0.85f),
            };
            m = Materials.Lit(smooth, 0f);
            m.name = "Factory_" + finish;
            m.SetColor("_Color", c.linear);
            m.SetFloat("_Metallic", metal);
            return Mats[finish] = m;
        }

        private static readonly System.Collections.Generic.Dictionary<string, Material> Mats = new();

        /// <summary>The finishes and the levels of detail on a copy of the model (the game's reel and the shop's preview).
        /// LOD1 (0.2 mm chords) is what the angler sees in the hand: its error is below a pixel there.</summary>
        public static void Dress(GameObject model)
        {
            var levels = new[] { new System.Collections.Generic.List<Renderer>(), new System.Collections.Generic.List<Renderer>(), new System.Collections.Generic.List<Renderer>() };
            foreach (var r in model.GetComponentsInChildren<Renderer>(true))
            {
                // <Group>_<finish>_L<n>: glTFast puts the renderer on the mesh's node (or a child of it)
                string name = r.name.Contains("_L") ? r.name : r.transform.parent != null ? r.transform.parent.name : r.name;
                var parts = name.Split('_');
                if (parts.Length < 3 || parts[^1].Length != 2 || parts[^1][0] != 'L')
                    continue;
                r.sharedMaterial = MaterialFor(parts[1]);
                int level = parts[^1][1] - '0';
                if (level is >= 0 and < 3)
                    levels[level].Add(r);
            }
            if (levels[0].Count == 0)
                return;
            var group = model.GetComponent<LODGroup>() ?? model.AddComponent<LODGroup>();
            group.SetLODs(new[]
            {
                new LOD(0.35f, levels[0].ToArray()),
                new LOD(0.05f, levels[1].ToArray()),
                new LOD(0.003f, levels[2].ToArray()),
            });
            group.RecalculateBounds();
        }

        /// <summary>
        /// Puts the reel's foot on the seat's datum (ReelMount.FootDatum) and makes the moving pivots: the bail under the
        /// rotor, the spool (with the wound line, FS/Tackle mode 10 in the line's colour) under a mover named SpoolMove at
        /// the rotor's axis. The model is dressed first (Dress).
        /// </summary>
        internal static Rig Assemble(Transform model, string id, LineData? line)
        {
            var frame = FrameOf(id) ?? new Frame();
            Dress(model.gameObject);
            model.localPosition = ReelMount.FootDatum - M(frame.foot);
            model.localRotation = Quaternion.identity;
            var rotor = ModelLibrary.Find(model, "Rotor");
            var crank = ModelLibrary.Find(model, "Crank");
            var bail = ModelLibrary.Find(model, "Bail");
            var spool = ModelLibrary.Find(model, "Spool");
            if (bail != null && rotor != null)
                bail.SetParent(rotor, true);
            Transform? mover = null, wound = null;
            MeshRenderer? woundRenderer = null;
            var w = frame.winding ?? new Winding();
            var band = new Vector2(w.start, w.end);
            if (spool != null)
            {
                // the mover turns about the model's Y axis (the rotor's) and slides along it: it stands at the origin
                mover = new GameObject("SpoolMove").transform;
                mover.SetParent(spool.parent, false);
                spool.SetParent(mover, true);
                if (w.max_radius > 0f && w.end > w.start)
                {
                    wound = new GameObject("SpoolLine").transform;
                    wound.SetParent(mover, false);
                    var shell = new GameObject("Shell");
                    shell.transform.SetParent(wound, false);
                    shell.AddComponent<MeshFilter>().sharedMesh = Fishing.WoundLine(w.max_radius, w.start + 0.0003f, w.end - 0.0003f);
                    woundRenderer = shell.AddComponent<MeshRenderer>();
                    woundRenderer.sharedMaterial = Fishing.SpoolMaterial(line);
                    woundRenderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                }
            }
            // the line leaves the wound line on its top (towards the rod) at the roller's place along the axis
            var exit = new GameObject("LineExit").transform;
            exit.SetParent(model, false);
            float exitAlong = frame.line_exit is { Length: 3 } le ? le[1] : w.end;
            exit.localPosition = new Vector3(0f, exitAlong, Mathf.Max(w.max_radius, 0.02f) + 0.0005f);
            var crankAt = crank != null ? crank.localPosition : M(frame.pivots?.Crank);
            var bailAxis = frame.bail_open_sign * M(frame.bail_axis is { Length: 3 } ? frame.bail_axis : new[] { 1f, 0f, 0f });
            if (model.GetComponent<LODGroup>() is { } lod)
                lod.RecalculateBounds();
            return new Rig(rotor, crank, bail, mover, wound, exit, woundRenderer, bailAxis.normalized,
                M(frame.knob) - crankAt, frame.oscillation_stroke * 0.5f, frame.foot_length * 0.5f, w.max_radius, band);
        }
    }
}

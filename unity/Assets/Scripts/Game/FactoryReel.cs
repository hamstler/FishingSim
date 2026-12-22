using System;
using System.Collections.Generic;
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
    /// <summary>
    /// Project Precision's rods (Models/factory/rod_*.glb + json, tools/equipment_factory cad/rod_spin.py): Handle and
    /// Seg0..Seg9 in the game's rod frame at their real length (no FitLength), the line's points at the guides
    /// (LineGuidePoint&lt;n&gt; under the sections), and the json's mounts (ReelMount, GripPoint, RearGripPoint) and section
    /// length, read per rod: the handles differ by style.
    /// </summary>
    public static class FactoryRod
    {
        public static bool Is(string? id) => id != null && id.StartsWith("factory/rod_", StringComparison.Ordinal);

        [Serializable]
        internal sealed class Info
        {
            public float section_length_m_for_game;
            public Mounts? mounts_m;
            public Grip? grip;
        }

        [Serializable]
        internal sealed class Mounts
        {
            public float[]? ReelMount, GripPoint, RearGripPoint, RodTip, RodRoot;
        }

        [Serializable]
        internal sealed class Grip
        {
            public float diameter_mm_at_grip, diameter_mm_rear;
        }

        private static readonly Dictionary<string, Info?> Infos = new();

        internal static Info? Of(string id)
        {
            if (!Infos.TryGetValue(id, out var info))
                Infos[id] = info = ModelLibrary.Json(id) is { } json ? JsonUtility.FromJson<Info>(json) : null;
            return info;
        }

        /// <summary>The json's point in the game's frame (glTF x flipped, as the model's nodes).</summary>
        private static Vector3? Point(float[]? a) => a is { Length: 3 } ? new Vector3(-a[0], a[1], a[2]) : null;

        public static float? Section(string id) => Of(id) is { section_length_m_for_game: > 0.05f } i ? i.section_length_m_for_game : null;
        public static Vector3? ReelMount(string id) => Point(Of(id)?.mounts_m?.ReelMount);
        public static Vector3? GripPoint(string id) => Point(Of(id)?.mounts_m?.GripPoint);
        public static Vector3? RearGripPoint(string id) => Point(Of(id)?.mounts_m?.RearGripPoint);

        /// <summary>The butt cap's end along the rod (RodRoot's y): it depends on the rod's handle style since V0.6
        /// (-0.10 .. -0.74 m in the catalogue; rod_raiden_270 -0.26), so the Godot frame's fixed -0.33 does not fit.</summary>
        public static float? ButtY(string id) => Of(id)?.mounts_m?.RodRoot is { Length: 3 } r ? r[1] : null;

        /// <summary>The line's points at the guides, from the butt (LineGuidePoint0..), under the model.</summary>
        public static List<Transform> Guides(Transform model)
        {
            var guides = new List<Transform>();
            for (int i = 0; i < 32 && ModelLibrary.Find(model, "LineGuidePoint" + i) is { } g; i++)
                guides.Add(g);
            // The ceramic tip-top has a separate marker on the last bending segment.
            if (ModelLibrary.Find(model, "RodTip") is { } tip &&
                (guides.Count == 0 || (tip.position - guides[^1].position).sqrMagnitude > 1e-10f))
                guides.Add(tip);
            return guides;
        }
    }

    /// <summary>
    /// The model shown for an item (Project Precision since 2026-12-13: the shop sells the factory's rods and reels, the
    /// Meshy models stay only as the fallback). An item's own factory model is shown; a factory model whose file is
    /// missing (a checkout without tools/unity/factory_gear.py --models, e.g. CI) gives way to the angler's factory pair,
    /// else to a Meshy model of the item's kind; an item still on a Meshy model (an old save's retired item) shows the
    /// factory pair in the hands (AnglerMotion.FirstPersonGear), unless a smoke asks for the items' own models.
    /// </summary>
    public static class ShownGear
    {
        public const string MeshyRod = "rods/float_ostoja", MeshyReel = "reels/small_hokuto";

        private static readonly Dictionary<string, bool> Present = new();

        /// <summary>The model's file is in StreamingAssets/Models (read once per id).</summary>
        public static bool Has(string id)
        {
            if (!Present.TryGetValue(id, out bool has))
                Present[id] = has = System.IO.File.Exists(ModelLibrary.FileOf(id));
            return has;
        }

        private static string MeshyRodOf(RodData? rod) => rod?.Kind switch
        {
            RodKind.Spinning => "rods/spin_kaminari",
            RodKind.Bottom => "rods/feeder_ostoja",
            RodKind.Carp => "rods/carp_ostoja",
            _ => MeshyRod,
        };

        public static string Rod(RodData? rod)
        {
            string id = rod != null && rod.Model.Length > 0 ? rod.Model : MeshyRod;
            if (FactoryRod.Is(id))
                return Has(id) ? id : AnglerMotion.FactoryGear ? AnglerMotion.FactoryRodId : MeshyRodOf(rod);
            return AnglerMotion.FirstPersonGear ? AnglerMotion.FactoryRodId : id;
        }

        public static string Reel(ReelData? reel)
        {
            string id = reel != null && reel.Model.Length > 0 ? reel.Model : MeshyReel;
            if (FactoryReel.Is(id))
                return Has(id) ? id : AnglerMotion.FactoryGear ? AnglerMotion.FactoryReelId : MeshyReel;
            return AnglerMotion.FirstPersonGear ? AnglerMotion.FactoryReelId : id;
        }
    }

    public static class FactoryReel
    {
        public static bool Is(string? id) => id != null && id.StartsWith("factory/", StringComparison.Ordinal) && !FactoryRod.Is(id);

        [Serializable]
        internal sealed class Frame
        {
            public Pivots? pivots;
            public float[]? foot, knob, line_exit, bail_axis;
            public float bail_open_sign = -1f;
            public Winding? winding;
            public float oscillation_stroke = 0.015f, foot_length = 0.052f;
            // the family generator's json (cad/family_game.py): named points and group pivots, the winding in mm
            public Points? points;
            public Groups? groups;
            public Real? real;

            /// <summary>The family generator's points and mm in this frame's fields (cad/game_reel.py's names, metres).</summary>
            internal Frame Normalised()
            {
                static bool Has(float[]? a) => a is { Length: 3 };
                if (groups != null && !Has(pivots?.Crank) && Has(groups.Crank?.pivot))
                    pivots = new Pivots
                    {
                        Body = groups.Body?.pivot, Spool = groups.Spool?.pivot, Rotor = groups.Rotor?.pivot,
                        Bail = groups.Bail?.pivot, Crank = groups.Crank?.pivot,
                    };
                if (points != null)
                {
                    if (!Has(foot) && Has(points.ReelFoot)) foot = points.ReelFoot;
                    if (!Has(knob) && Has(points.KnobPivot)) knob = points.KnobPivot;
                    if (!Has(line_exit) && Has(points.LineExitPoint)) line_exit = points.LineExitPoint;
                    if (!Has(bail_axis) && Has(points.BailAxis)) bail_axis = points.BailAxis;
                    if (points.BailOpenSign != 0f) bail_open_sign = points.BailOpenSign;
                }
                if (winding != null && winding.max_radius <= 0f && winding.MaxWindingRadius > 0f)
                {
                    winding.core_radius = winding.CoreRadius * 0.001f;
                    winding.max_radius = winding.MaxWindingRadius * 0.001f;
                    winding.start = winding.WindingStartY * 0.001f;
                    winding.end = winding.WindingEndY * 0.001f;
                    winding.taper = winding.WindingTaper * 0.001f;
                }
                if (real != null && real.stroke_mm > 0f)
                    oscillation_stroke = real.stroke_mm * 0.001f;
                return this;
            }
        }

        [Serializable]
        internal sealed class Points
        {
            public float[]? ReelFoot, KnobPivot, KnobGrip, HandlePivot, LineExitPoint, BailAxis;
            public float BailOpenSign;
        }

        [Serializable]
        internal sealed class Group
        {
            public float[]? pivot;
        }

        [Serializable]
        internal sealed class Groups
        {
            public Group? Body, Spool, Rotor, Bail, Crank;
        }

        [Serializable]
        internal sealed class Real
        {
            public float stroke_mm;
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
            public float CoreRadius, MaxWindingRadius, WindingStartY, WindingEndY, WindingTaper;   // the family json, mm
        }

        /// <summary>The generator's frame to the model's (Unity's x flip, as the Meshy reels' json).</summary>
        private static Vector3 M(float[]? a) => a is { Length: 3 } ? new Vector3(-a[0], a[1], a[2]) : Vector3.zero;

        private static readonly Dictionary<string, Frame?> Frames = new();

        /// <summary>The reel's json, read once per id.</summary>
        internal static Frame? FrameOf(string id)
        {
            if (!Frames.TryGetValue(id, out var frame))
                Frames[id] = frame = ModelLibrary.Json(id) is { } json ? JsonUtility.FromJson<Frame>(json).Normalised() : null;
            return frame;
        }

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
                "anodized" => (new Color(0.16f, 0.165f, 0.18f), 0.9f, 0.6f),
                "polished" => (new Color(0.8f, 0.8f, 0.82f), 1f, 0.88f),
                "brushed" => (new Color(0.55f, 0.56f, 0.58f), 1f, 0.55f),
                "satin_plastic" => (new Color(0.05f, 0.05f, 0.055f), 0f, 0.45f),
                "eva" => (new Color(0.04f, 0.04f, 0.04f), 0f, 0.2f),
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

        /// <summary>
        /// The material of a factory reel's mesh by its node's name: &lt;Group&gt;_&lt;finish&gt;_L&lt;n&gt; (cad/game_reel.py) or
        /// &lt;Group&gt;_&lt;finish&gt;_&lt;rrggbb&gt;_L&lt;n&gt; (cad/family_game.py: the finish may hold an underscore, the colour
        /// is sRGB); null when the name is neither.
        /// </summary>
        public static Material? FinishOf(string node)
        {
            var parts = node.Split('_');
            if (parts.Length < 3 || parts[^1].Length != 2 || parts[^1][0] != 'L')
                return null;
            string hex = parts[^2];
            if (parts.Length < 4 || hex.Length != 6 || !int.TryParse(hex, System.Globalization.NumberStyles.HexNumber, null, out int rgb))
                return MaterialFor(parts[1]);
            string finish = string.Join("_", parts, 1, parts.Length - 3);
            string key = finish + "#" + hex;
            if (Mats.TryGetValue(key, out var m) && m != null)
                return m;
            var basis = MaterialFor(finish);
            m = new Material(basis) { name = "Factory_" + key };
            m.SetColor("_Color", new Color(((rgb >> 16) & 255) / 255f, ((rgb >> 8) & 255) / 255f, (rgb & 255) / 255f).linear);
            return Mats[key] = m;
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
                if (FinishOf(name) is not { } material)
                    continue;
                r.sharedMaterial = material;
                int level = name[^1] - '0';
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

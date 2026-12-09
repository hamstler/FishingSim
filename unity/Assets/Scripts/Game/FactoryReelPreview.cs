using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using FishingSim.Data;
using GLTFast;
using UnityEngine;
using Object = UnityEngine.Object;

namespace FishingSim.Game
{
    /// <summary>
    /// Project Precision preview (smoke only, FISHSIM_FACTORY_REEL=&lt;folder of the generator's part GLBs&gt;): the
    /// factory reel's parts hung under the rod's seat in place of the Meshy reel, with its LineWindingMesh, for renders
    /// from the angler's view. A static preview: the parts do not turn with the crank (the factory reel is not yet
    /// wired into Fishing's reel mechanics; that waits for the user's acceptance of the geometry).
    /// The parts are in the generator's frame (mm; +Y the spool axis forwards, +Z towards the foot, crank at -X),
    /// written to glTF as (x, z, -y) in metres; glTFast adds Unity's x flip. The reel model's own frame in Fishing
    /// (+Y along the rod to the tip, +Z up to the seat) is the generator's frame in
    /// metres turned half round its Y axis (x -> -x, which in Unity's left-handed frame keeps the crank on the
    /// angler's left), and the generator's ReelFoot point goes to ReelMount.FootDatum.
    /// </summary>
    public static class FactoryReelPreview
    {
        public static string? Folder => Environment.GetEnvironmentVariable("FISHSIM_FACTORY_REEL") is { Length: > 0 } f
            ? f : null;

        private static readonly string[] Parts =
        {
            "Body", "SidePlate", "RearProtector", "Screws", "Spool", "LineClip", "DragKnob", "Rotor",
            "BailArm", "Roller", "BailWire", "BailHolder", "BailScrews", "Crank", "Knob",
        };

        /// <summary>Loads the parts and puts them under <paramref name="reelModel"/>; hides the reel shown there.</summary>
        public static IEnumerator Show(Transform reelModel, LineData? line, float fill, Action<string> log)
        {
            string? dir = Folder;
            if (dir == null || !Directory.Exists(dir))
            {
                log($"FACTORY reel folder missing: {dir}");
                yield break;
            }
            var meta = File.ReadAllText(Path.Combine(dir, "parts.json"));
            var points = JsonUtility.FromJson<Points>(ExtractObject(meta, "_points"));
            var winding = JsonUtility.FromJson<Winding>(ExtractObject(meta, "_winding"));
            foreach (var r in reelModel.GetComponentsInChildren<Renderer>())
                r.enabled = false;
            var frame = new GameObject("FactoryReel").transform;
            frame.SetParent(reelModel, false);
            Vector3 foot = points.ReelFoot is { Length: 3 } f3 ? new Vector3(-f3[0], f3[1], f3[2]) * 0.001f : Vector3.zero;
            frame.localPosition = ReelMount.FootDatum - foot;
            var loads = new List<(string Name, Task<GameObject?> Task)>();
            foreach (var p in Parts)
            {
                string path = Path.Combine(dir, p + ".glb");
                if (File.Exists(path))
                    loads.Add((p, Load(path, frame)));
            }
            foreach (var (name, task) in loads)
            {
                while (!task.IsCompleted)
                    yield return null;
                if (task.Result is not { } go)
                {
                    log($"FACTORY part {name} not loaded");
                    continue;
                }
                go.name = name;
                // glTFast: Unity = (-gx, gy, gz) of the glTF (x, z, -y) -> (-x, z, -y). A proper turn (no mirror:
                // the scale (-1, 1, -1) is a half turn about Y) lays it into the reel frame as (-x, y, z): spool
                // forwards, foot up to the seat. The generator's crank side (-x, the angler's left in its
                // right-handed frame) stays on the left; the earlier scale (1, 1, -1) mirrored the reel and put the
                // crank on the right.
                go.transform.localRotation = Quaternion.LookRotation(Vector3.up, Vector3.forward);
                go.transform.localScale = new Vector3(-1f, 1f, -1f);
                go.transform.localPosition = Vector3.zero;
                var mat = MaterialFor(name);
                foreach (var r in go.GetComponentsInChildren<Renderer>())
                {
                    r.sharedMaterial = mat;
                    r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.On;
                }
            }
            // the wound line: an independent mesh along the spool axis (+Y of the generator frame)
            var wind = new GameObject("LineWinding");
            wind.transform.SetParent(frame, false);
            var w = wind.AddComponent<LineWindingMesh>();
            w.Axis = Vector3.up;
            if (winding != null && winding.CoreRadius > 0f)
            {
                w.CoreRadius = winding.CoreRadius * 0.001f;
                w.WindingTaper = winding.WindingTaper * 0.001f;
                w.MaxWindingRadius = winding.MaxWindingRadius * 0.001f;
                w.StartAlong = winding.WindingStartY * 0.001f;
                w.EndAlong = winding.WindingEndY * 0.001f;
            }
            float metres = fill * w.CapacityMetres(line?.Diameter ?? 0.25f);   // metres of this line, as the game counts them
            w.SetLine(line, metres);
            log($"FACTORY reel shown: {loads.Count} parts, line {line?.ItemId} {metres:0} m of {w.CapacityMetres(line?.Diameter ?? 0.25f):0} m, fill {w.Fill:0.00}");
        }

        private static async Task<GameObject?> Load(string path, Transform parent)
        {
            var bytes = await Task.Run(() => File.ReadAllBytes(path));
            var gltf = new GltfImport();
            if (!await gltf.LoadGltfBinary(bytes, new Uri(path)))
                return null;
            var go = new GameObject("part");
            go.transform.SetParent(parent, false);
            if (!await gltf.InstantiateMainSceneAsync(go.transform))
            {
                Object.Destroy(go);
                return null;
            }
            Keep.Add(gltf);
            return go;
        }

        private static readonly List<GltfImport> Keep = new();
        private static readonly Dictionary<string, Material> Mats = new();

        /// <summary>Plain PBR finishes per part (the game's FS/Lit): anodised gunmetal body, satin graphite rotor,
        /// copper-anodised spool, polished steel, rubber.</summary>
        private static Material MaterialFor(string part)
        {
            (Color c, float metal, float smooth) = part switch
            {
                "Body" or "SidePlate" or "DragKnob" => (new Color(0.16f, 0.165f, 0.18f), 1f, 0.62f),
                "RearProtector" or "LineClip" => (new Color(0.05f, 0.05f, 0.055f), 0f, 0.35f),
                "Rotor" => (new Color(0.07f, 0.072f, 0.078f), 0.2f, 0.5f),
                "Spool" => (new Color(0.56f, 0.24f, 0.12f), 1f, 0.66f),
                "Knob" => (new Color(0.05f, 0.05f, 0.05f), 0f, 0.25f),
                "Crank" => (new Color(0.62f, 0.63f, 0.65f), 1f, 0.7f),
                _ => (new Color(0.8f, 0.8f, 0.82f), 1f, 0.85f),   // screws, bail, roller: polished steel
            };
            if (Mats.TryGetValue(part, out var m))
                return m;
            m = Materials.Lit(smooth, 0f);
            m.name = "Factory" + part;
            m.SetColor("_Color", c.linear);
            m.SetFloat("_Metallic", metal);
            return Mats[part] = m;
        }

        /// <summary>The JSON text of one top-level object member (JsonUtility cannot read a dictionary).</summary>
        private static string ExtractObject(string json, string key)
        {
            int i = json.IndexOf("\"" + key + "\"", StringComparison.Ordinal);
            if (i < 0)
                return "{}";
            int s = json.IndexOf('{', i), depth = 0;
            for (int j = s; j < json.Length; j++)
            {
                if (json[j] == '{') depth++;
                else if (json[j] == '}' && --depth == 0)
                    return json.Substring(s, j - s + 1);
            }
            return "{}";
        }

        [Serializable]
        private sealed class Points
        {
            public float[]? ReelFoot;
        }

        [Serializable]
        private sealed class Winding
        {
            public float CoreRadius, WindingTaper, MaxWindingRadius, WindingStartY, WindingEndY;
        }
    }
}

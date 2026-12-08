using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// FISHSIM_SMOKE_ONLY=reelgaps: close-ups of every reel model's seams (the rotor against the body, the spool
    /// against the rotor's cup, the bail's ends, the crank's hub) as the game puts the reel together, on a bright green
    /// background so any gap through the model shows as green. Per reel: the modelled size at rest, turned (rotor 70
    /// degrees, the spool at the front of its stroke) and with the bail open at the back of the stroke; the series'
    /// smallest and largest sizes turned. reelgap_&lt;reel&gt;_&lt;shape&gt;_&lt;pose&gt;_&lt;view&gt;.png, and per reel a
    /// count of green pixels inside the reel's outline (SMOKE reelgap lines).
    /// </summary>
    public sealed partial class Smoke
    {
        private IEnumerator ReelGapShots()
        {
            var ids = ModelLibrary.IdsIn("reels");
            yield return ModelLibrary.Preload(ids);
            const int layer = 30;
            var root = new GameObject("ReelGapStudio").transform;
            root.position = new Vector3(0f, 400f, 0f);
            var cam = new GameObject("ReelGapCamera").AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            var green = new Color(0f, 0.85f, 0.25f);
            cam.backgroundColor = green;
            cam.cullingMask = 1 << layer;
            cam.nearClipPlane = 0.005f;
            cam.farClipPlane = 50f;
            cam.fieldOfView = 30f;
            cam.allowHDR = false;
            cam.enabled = false;
            var key = new GameObject("ReelGapKey").AddComponent<Light>();
            key.type = LightType.Directional;
            key.cullingMask = 1 << layer;
            key.intensity = 1.25f;
            key.color = new Color(1f, 0.97f, 0.92f);
            key.transform.rotation = Quaternion.Euler(38f, -35f, 0f);
            var fill = new GameObject("ReelGapFill").AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.cullingMask = 1 << layer;
            fill.intensity = 0.55f;
            fill.color = new Color(0.85f, 0.9f, 1f);
            fill.transform.rotation = Quaternion.Euler(20f, 150f, 0f);
            const int w = 1200, h = 900;
            var rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32) { antiAliasing = 8 };
            cam.targetTexture = rt;
            HdLook.Studio(cam);
            var shot = new Texture2D(w, h, TextureFormat.RGB24, false);
            bool fog = RenderSettings.fog;
            RenderSettings.fog = false;
            // the background as it comes out of the studio's render (exposure, tonemapping): measured once on an empty frame
            Color seen = green;
            bool measured = false;

            int Snap(string name, Transform model, Vector3 target, Vector3 from, float distance)
            {
                var t = model.TransformPoint(target);
                cam.transform.position = t + model.TransformDirection(from.normalized) * distance;
                cam.transform.LookAt(t, model.TransformDirection(Vector3.forward));
                HdLook.StudioRender(cam);
                RenderTexture.active = rt;
                shot.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                shot.Apply(false);
                RenderTexture.active = null;
                SaveFull(shot, name);
                return Holes(shot);
            }

            // green pixels with the reel's own colours on both sides along a row or a column: background seen through the
            // reel, not round it
            int Holes(Texture2D tex)
            {
                var px = tex.GetPixels32();
                bool Bg(Color32 c) => Mathf.Abs(c.r / 255f - seen.r) < 0.09f && Mathf.Abs(c.g / 255f - seen.g) < 0.09f
                    && Mathf.Abs(c.b / 255f - seen.b) < 0.09f;
                var bg = new bool[px.Length];
                for (int i = 0; i < px.Length; i++) bg[i] = Bg(px[i]);
                var rowIn = new bool[px.Length];
                for (int y = 0; y < h; y++)
                {
                    int first = -1, last = -1;
                    for (int x = 0; x < w; x++)
                        if (!bg[y * w + x]) { if (first < 0) first = x; last = x; }
                    for (int x = first + 1; first >= 0 && x < last; x++) rowIn[y * w + x] = true;
                }
                int n = 0;
                for (int x = 0; x < w; x++)
                {
                    int first = -1, last = -1;
                    for (int y = 0; y < h; y++)
                        if (!bg[y * w + x]) { if (first < 0) first = y; last = y; }
                    for (int y = first + 1; first >= 0 && y < last; y++)
                        if (bg[y * w + x] && rowIn[y * w + x]) n++;
                }
                return n;
            }

            {
                cam.transform.position = root.position + Vector3.up * 5f;
                cam.transform.LookAt(root.position + Vector3.up * 10f);
                HdLook.StudioRender(cam);
                RenderTexture.active = rt;
                shot.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                shot.Apply(false);
                RenderTexture.active = null;
                seen = shot.GetPixel(w / 2, h / 2);
                measured = true;
                Debug.Log($"SMOKE reelgap background {seen} (asked {green}, measured {measured})");
            }

            // close-ups round the rotor's back (the model's frame: the spool's axis is +y, the rod side +z, the crank at +x)
            var views = new (string Name, Vector3 From)[]
            {
                ("crank", new Vector3(1f, 0.15f, 0.35f)),
                ("far", new Vector3(-1f, 0.1f, 0.3f)),
                ("top", new Vector3(-0.35f, -0.55f, 1f)),
                ("below", new Vector3(0.3f, 0.6f, -1f)),
                ("front", new Vector3(-0.45f, 1f, -0.15f)),
            };
            int total = 0;
            foreach (var reelId in ids)
            {
                if (!(ModelLibrary.Json(reelId) is { } json && JsonUtility.FromJson<Fishing.ReelFrame>(json) is { rotor: { Length: 3 } r } frames0))
                    continue;
                var sizes = new List<FishingSim.Data.ReelData>();
                foreach (var reel in Tackle.Reels)
                    if (reel.Model == reelId)
                        sizes.Add(reel);
                sizes.Sort((x, y) => Core.Physics.SpoolCapacity.SizeFromName(x.DisplayName, x.LineCapacity)
                    .CompareTo(Core.Physics.SpoolCapacity.SizeFromName(y.DisplayName, y.LineCapacity)));
                var shapes = new List<(string Name, ReelSizes.Shape Shape, float Scale, int Poses)> { ("model", ReelSizes.Same, 1f, 3) };
                if (sizes.Count > 0)
                {
                    var lo = sizes[0];
                    var hi = sizes[sizes.Count - 1];
                    shapes.Add(("smallest", ReelSizes.Of(lo), lo.ModelScale > 0.1f ? lo.ModelScale : 1f, 1));
                    if (hi != lo)
                        shapes.Add(("largest", ReelSizes.Of(hi), hi.ModelScale > 0.1f ? hi.ModelScale : 1f, 1));
                }
                string name = reelId.Substring(reelId.IndexOf('/') + 1);
                int reelHoles = 0;
                foreach (var (shapeName, shape, scale, poses) in shapes)
                    for (int pose = 0; pose < poses; pose++)
                    {
                        var holder = new GameObject("Gap").transform;
                        holder.SetParent(root, false);
                        var model = ModelLibrary.Spawn(reelId, holder);
                        if (model == null)
                        {
                            Destroy(holder.gameObject);
                            continue;
                        }
                        TackleLook.DressTextured(model, Color.white);
                        var frames = JsonUtility.FromJson<Fishing.ReelFrame>(json);
                        var (rotor, crank, bail) = Fishing.AssembleReel(model.transform, frames);
                        var rotorAt = new Vector3(-r[0], r[1], r[2]);
                        var (spoolLine, _, _) = Fishing.DressSpool(model.transform, reelId, rotorAt, null, shape);
                        var bailAxis = frames.bail_axis is { Length: 3 } a ? new Vector3(-a[0], a[1], a[2]).normalized : Vector3.right;
                        bailAxis = ReelSizes.Apply(model.transform, shape, rotorAt, bailAxis);
                        ReelSeams.Seal(model.transform, spoolLine, Fishing.SmokeSpoolStroke(reelId) * shape.Axial);
                        model.transform.localScale = Vector3.one * scale;
                        // pose 1: turned, the spool at the front of its stroke; pose 2: turned the other way, the spool at
                        // the back, the bail open
                        int poseIndex = shapeName == "model" ? pose : 1;
                        if (poseIndex > 0)
                        {
                            float turn = poseIndex == 1 ? 70f : -125f;
                            if (rotor != null) rotor.localRotation = Quaternion.Euler(0f, turn, 0f);
                            if (crank != null) crank.localRotation = Quaternion.Euler(turn / 5.2f * 3f, 0f, 0f);
                            float stroke = Fishing.SmokeSpoolStroke(reelId) * shape.Axial * (poseIndex == 1 ? 1f : -1f);
                            if (spoolLine != null && spoolLine.parent is { name: "SpoolMove" } mover)
                                mover.localPosition += new Vector3(0f, stroke, 0f);
                            if (poseIndex == 2 && bail != null)
                                bail.localRotation = Quaternion.AngleAxis(-2.7f * Mathf.Rad2Deg, bailAxis);
                        }
                        yield return null;
                        foreach (var t in holder.GetComponentsInChildren<Transform>(true))
                            t.gameObject.layer = layer;
                        foreach (var rend in holder.GetComponentsInChildren<Renderer>(true))
                            rend.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                        string poseName = poseIndex == 0 ? "rest" : poseIndex == 1 ? "turned" : "open";
                        var target = rotorAt + new Vector3(0f, 0.012f, 0f);
                        var line = new System.Text.StringBuilder();
                        foreach (var (viewName, from) in views)
                        {
                            int holes = Snap($"reelgap_{name}_{shapeName}_{poseName}_{viewName}", model.transform, target, from, 0.2f * scale);
                            reelHoles += holes;
                            line.Append($" {viewName} {holes}");
                        }
                        Debug.Log($"SMOKE reelgap {name} {shapeName} {poseName} ({shape}): green inside px{line}");
                        Destroy(holder.gameObject);
                        yield return null;
                    }
                Debug.Log($"SMOKE reelgap {name}: {reelHoles} green px inside in all");
                total += reelHoles;
            }
            Debug.Log($"SMOKE reelgap total: {total} green px inside the reels");
            RenderSettings.fog = fog;
            RenderTexture.active = null;
            Destroy(shot);
            rt.Release();
            Destroy(cam.gameObject);
            Destroy(key.gameObject);
            Destroy(fill.gameObject);
            Destroy(root.gameObject);
        }
    }
}

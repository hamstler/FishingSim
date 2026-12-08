using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using FishingSim.Data;
using FishingSim.Game;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Benchmark
{
    /// <summary>
    /// Photorealistic_Lake_Benchmark (HDRP prototype, docs/GraphicsOverhaul): the game's own map (Lake: the real DEM, the
    /// shore, the ground kinds), its own models (trees, bushes, rocks, the Meshy reel and fish) under HDRP's physically
    /// based sky, volumetric clouds and fog, and HDRP Water. The terrain is made in the editor (HdrpBenchmark.Setup);
    /// here the models are placed, then eight fixed cameras are shot under each light preset and the frame time is
    /// measured. Screenshots go to FISHSIM_SMOKE_DIR (or shots/ beside the build).
    /// </summary>
    public sealed class LakeBenchmark : MonoBehaviour
    {
        public Light Sun = null!;
        public Camera Cam = null!;
        public Volume Volume = null!;
        public WaterSurface Water = null!;
        /// <summary>HDRP/Lit templates made by the editor setup (their variants are in the build).</summary>
        public Material LeafTemplate = null!, BarkTemplate = null!;

        private Lake _lake = null!;
        private readonly List<(string Name, Vector3 At, Vector3 Look)> _cams = new();
        private string _out = "";
        private System.Random _rng = new(7);

        // the game's own plant set (Forest.Plant: Meshy wood + photographed leaf cards, one unit high)
        private static readonly (string Id, float Height)[] Trees =
        {
            ("birch", 17f), ("oak", 18f), ("pine", 22f), ("spruce", 24f), ("willow", 11f), ("maple", 16f), ("rowan", 9f),
        };
        private static readonly (string Id, float Height)[] Bushes =
        {
            ("hazel", 4f), ("elder", 3.5f), ("dogwood", 2.5f), ("rose", 1.4f), ("juniper", 2.2f),
        };
        private static readonly string[] Rocks =
        {
            "rocks/boulder_01", "rocks/rock_07", "rocks/rock_09", "rocks/rock_moss_set_01_0", "rocks/rock_moss_set_01_2",
            "rocks/rock_moss_set_02_1", "rocks/rock_moss_set_02_3", "rocks/stone_01",
        };
        private readonly Dictionary<string, List<(Mesh Mesh, Material Material)>?> _plants = new();

        private IEnumerator Start()
        {
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = -1;
            _out = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR") is { Length: > 0 } dir
                ? dir : Path.Combine(Path.GetDirectoryName(Application.dataPath)!, "shots");
            Directory.CreateDirectory(_out);
            _lake = BenchmarkSite.MakeLake();
            Debug.Log($"BENCH map {_lake.Location.DisplayName}, start {_lake.StartPoint}, yaw {_lake.StartYaw:0}");

            var ids = new List<string> { "fish/szczupak", "reels/small_hokuto", "folding_wooden_stool", "rock_moss_set_01",
                "rock_moss_set_02", "stone_01", "dead_tree_trunk", "fern_02", "nettle_plant", "moss_01", "dry_branches_medium_01" };
            foreach (var t in Trees) ids.Add("plants/" + t.Id);
            foreach (var b in Bushes) ids.Add("plants/" + b.Id);
            ids.Add("shrub_03");
            ids.AddRange(Rocks);
            yield return ModelLibrary.Preload(ids);
            foreach (var id in ids)
                if (!ModelLibrary.Has(id))
                    Debug.LogWarning($"BENCH model missing: {id}");

            SetWaterLook();
            Place();
            yield return null;

            var presets = Environment.GetEnvironmentVariable("FISHSIM_BENCH_PRESETS") is { Length: > 0 } only
                ? only.Split(',') : new[] { "noon", "dawn", "overcast", "sunset", "night" };
            foreach (var preset in presets)
            {
                Apply(preset);
                foreach (var (name, at, look) in _cams)
                {
                    Water.underWater = at.y < -0.2f;
                    Cam.transform.position = at;
                    Cam.transform.rotation = Quaternion.LookRotation(look - at);
                    // TAA, exposure, volumetric clouds and fog settle over a few dozen frames
                    for (int i = 0; i < 45; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    File.WriteAllBytes(Path.Combine(_out, $"bench_{preset}_{name}.png"), shot.EncodeToPNG());
                    Destroy(shot);
                }
                Debug.Log($"BENCH preset {preset}: {_cams.Count} shots");
            }

            // frame time at noon from the angler's view and the panorama
            Apply("noon");
            foreach (var view in new[] { 0, 1 })
            {
                var (name, at, look) = _cams[view];
                Water.underWater = false;
                Cam.transform.SetPositionAndRotation(at, Quaternion.LookRotation(look - at));
                for (int i = 0; i < 60; i++)
                    yield return null;
                float sum = 0f, worst = 0f;
                const int frames = 300;
                for (int i = 0; i < frames; i++)
                {
                    yield return null;
                    sum += Time.unscaledDeltaTime;
                    worst = Mathf.Max(worst, Time.unscaledDeltaTime);
                }
                float ms = sum / frames * 1000f;
                Debug.Log($"BENCH perf {name}: {ms:0.00} ms avg ({1000f / ms:0} fps), worst {worst * 1000f:0.0} ms, " +
                          $"{Screen.width}x{Screen.height}, GPU {SystemInfo.graphicsDeviceName}, VRAM {SystemInfo.graphicsMemorySize} MB");
            }
            Debug.Log("BENCH DONE");
            Application.Quit();
        }

        private float H(float x, float z) => _lake.HeightAt(x, z);
        private Vector3 Ground(float x, float z) => new(x, H(x, z), z);

        /// <summary>The trees, bushes, shore rocks and logs, the vegetation group, the fish and the gear; the cameras.</summary>
        private void Place()
        {
            var start = _lake.StartPoint;
            start.y = H(start.x, start.z);
            float yaw = _lake.StartYaw * Mathf.Deg2Rad;
            var fwd = new Vector3(Mathf.Sin(yaw), 0f, Mathf.Cos(yaw));
            var right = new Vector3(fwd.z, 0f, -fwd.x);
            // the water's edge straight ahead
            var shore = start;
            for (float d = 0f; d < 80f; d += 0.25f)
            {
                var p = start + fwd * d;
                if (H(p.x, p.z) < 0f)
                {
                    shore = new Vector3(p.x, 0f, p.z);
                    break;
                }
            }
            Debug.Log($"BENCH shore {Vector3.Distance(start, shore):0.0} m ahead");

            // trees: forest ground by the map's own forest density, a looser belt of willows and birches along the shore,
            // nothing within 14 m of the angler's spot (the view over the lake stays open)
            var root = new GameObject("Vegetation").transform;
            int trees = 0, bushes = 0;
            var (x0, z0, x1, z1) = BenchmarkSite.Bounds(_lake);
            int row = 0;
            for (float z = z0; z < z1; z += 5.5f, row++)
            {
                int col = 0;
                for (float x = x0; x < x1; x += 5.5f, col++)
                {
                    float px = x + (float)_rng.NextDouble() * 4.5f, pz = z + (float)_rng.NextDouble() * 4.5f;
                    float h = H(px, pz);
                    float far = new Vector2(px - start.x, pz - start.z).magnitude;
                    if (h < 0.25f || far < 14f || far > 900f)
                        continue;
                    // past 320 m one cell in four (the hills round the lake, seen from afar)
                    if (far > 320f && ((row | col) & 1) != 0)
                        continue;
                    bool forest = _lake.IsForest(px, pz, h);
                    float density = forest ? Mathf.Clamp01(_lake.ForestDensity(px, pz)) : 0f;
                    bool bank = h < 2.2f && NearWater(px, pz, 12f);
                    double roll = _rng.NextDouble();
                    if (forest && roll < 0.55f * density)
                    {
                        // conifers higher up, broadleaves low and near water
                        int kind = h > 12f ? (roll < 0.3 * density ? 3 : 2) : new[] { 0, 1, 2, 0, 3 }[_rng.Next(5)];
                        if (h <= 12f && _rng.NextDouble() < 0.35)
                            kind = new[] { 5, 6, 1 }[_rng.Next(3)];
                        if (PlacePlant(Trees[kind].Id, new Vector3(px, h - 0.1f, pz), Trees[kind].Height * Range(0.7f, 1.15f), root))
                            trees++;
                    }
                    else if (bank && roll < 0.12)
                    {
                        int kind = roll < 0.06 ? 4 : 0;
                        if (PlacePlant(Trees[kind].Id, new Vector3(px, h - 0.1f, pz), Trees[kind].Height * Range(0.6f, 1f), root))
                            trees++;
                    }
                    else if ((bank || forest) && roll < 0.3 && far < 320f)
                    {
                        var b = Bushes[_rng.Next(Bushes.Length)];
                        if (PlacePlant(b.Id, new Vector3(px, h - 0.05f, pz), b.Height * Range(0.6f, 1.2f), root))
                            bushes++;
                    }
                }
            }
            Debug.Log($"BENCH vegetation: {trees} trees, {bushes} bushes");

            // the shore near the angler: mossy rocks, a fallen trunk, branches
            for (int i = 0; i < 9; i++)
            {
                var p = shore + right * Range(-18f, 18f) + fwd * Range(-2.5f, 0.5f);
                if (Mathf.Abs(Vector3.Dot(p - shore, right)) < 2.5f)
                    continue;
                if (_rng.NextDouble() < 0.2)
                    Spawn("dry_branches_medium_01", Ground(p.x, p.z) - Vector3.up * 0.03f, 0f, root);
                else
                    Spawn(Rocks[_rng.Next(Rocks.Length)], Ground(p.x, p.z) - Vector3.up * 0.1f, Range(0.25f, 0.8f), root);
            }
            var log = shore + right * 7f - fwd * 2.5f;
            Spawn("dead_tree_trunk", Ground(log.x, log.z) - Vector3.up * 0.15f, 0f, root, yawDeg: 70f);

            // a group of plants for the vegetation close-up
            var veg = start - fwd * 2.5f + right * 4f;
            foreach (var (id, off) in new[] { ("fern_02", new Vector2(0f, 0f)), ("fern_02", new Vector2(0.9f, 0.4f)),
                         ("nettle_plant", new Vector2(-0.7f, 0.5f)), ("moss_01", new Vector2(0.3f, -0.6f)), ("rocks/rock_moss_set_01_2", new Vector2(-0.5f, -0.8f)), ("shrub_03", new Vector2(1.6f, -0.9f)) })
            {
                var p = veg + right * off.x + fwd * off.y;
                Spawn(id, Ground(p.x, p.z) - Vector3.up * 0.03f, id.StartsWith("rocks/") ? 0.45f : 0f, root);
            }

            // the catch on the grass beside the angler, lying on its side
            var fishAt = start + right * 1.3f + fwd * 0.6f;
            fishAt = Ground(fishAt.x, fishAt.z);
            var fish = ModelLibrary.Spawn("fish/szczupak");
            if (fish != null)
            {
                var b = ModelLibrary.BoundsOf("fish/szczupak");
                float k = 0.72f / Mathf.Max(b.size.z, 0.01f);
                var holder = new GameObject("Catch").transform;
                fish.transform.SetParent(holder, false);
                fish.transform.localScale = Vector3.one * k;
                fish.transform.localPosition = -b.center * k;
                holder.position = fishAt + Vector3.up * 0.045f;
                holder.rotation = Quaternion.LookRotation(right + fwd * 0.4f) * Quaternion.Euler(0f, 0f, 88f);
            }

            // the gear: the stool with the reel on it
            var gearAt = start - right * 1.4f + fwd * 0.4f;
            gearAt = Ground(gearAt.x, gearAt.z);
            var stool = Spawn("folding_wooden_stool", gearAt, 0f, null, yawDeg: _lake.StartYaw + 20f);
            float seat = stool != null ? Top(stool) : gearAt.y + 0.45f;
            var reel = ModelLibrary.Spawn("reels/small_hokuto");
            if (reel != null && ModelLibrary.Json("reels/small_hokuto") is { } json && JsonUtility.FromJson<Fishing.ReelFrame>(json) is { } frames)
            {
                Fishing.AssembleReel(reel.transform, frames);
                // lying on its side on the seat, the foot towards the angler
                reel.transform.position = new Vector3(gearAt.x, seat, gearAt.z);
                reel.transform.rotation = Quaternion.LookRotation(Vector3.up, fwd) * Quaternion.Euler(0f, 0f, 90f);
                float bottom = Bottom(reel);
                reel.transform.position += Vector3.up * (seat - bottom);
            }

            var eye = start + Vector3.up * 1.68f;
            var behind = start - fwd * 26f;
            _cams.Add(("1_angler", eye, eye + fwd * 30f - Vector3.up * 2.6f));
            _cams.Add(("2_panorama", new Vector3(behind.x, Mathf.Max(H(behind.x, behind.z), 0f) + 19f, behind.z), shore + fwd * 70f));
            var w = shore + fwd * 1.2f;
            _cams.Add(("3_water", new Vector3(w.x, 1.1f, w.z), shore + fwd * 5.5f));
            var s = shore + right * 5f - fwd * 1.5f;
            _cams.Add(("4_shore", Ground(s.x, s.z) + Vector3.up * 1.3f, shore - right * 3f + fwd * 0.5f));
            var v = veg - right * 2.4f - fwd * 0.6f;
            _cams.Add(("5_vegetation", Ground(v.x, v.z) + Vector3.up * 1.0f, Ground(veg.x, veg.z) + Vector3.up * 0.4f));
            // under water: out where it is at least 2 m deep, looking back at the bank
            var u = shore + fwd * 6f;
            for (float d = 6f; d < 60f && H(u.x, u.z) > -2.2f; d += 1f)
                u = shore + fwd * d;
            _cams.Add(("6_underwater", new Vector3(u.x, Mathf.Max(H(u.x, u.z) + 0.8f, -1.6f), u.z), shore + Vector3.down * 1.2f));
            _cams.Add(("7_fish", fishAt + Vector3.up * 0.5f - right * 0.35f - fwd * 0.25f, fishAt + Vector3.up * 0.04f));
            _cams.Add(("8_gear", new Vector3(gearAt.x, seat, gearAt.z) + Vector3.up * 0.22f + right * 0.28f - fwd * 0.18f,
                new Vector3(gearAt.x, seat + 0.05f, gearAt.z)));
        }

        private bool NearWater(float x, float z, float r)
        {
            for (int i = 0; i < 8; i++)
            {
                float a = i * Mathf.PI / 4f;
                if (H(x + Mathf.Cos(a) * r, z + Mathf.Sin(a) * r) < 0f)
                    return true;
            }
            return false;
        }

        private float Range(float a, float b) => a + (float)_rng.NextDouble() * (b - a);

        /// <summary>A model at a spot, scaled to <paramref name="height"/> metres (0 = as modelled), turned at random.</summary>
        private GameObject? Spawn(string id, Vector3 at, float height, Transform? parent, float yawDeg = float.NaN)
        {
            var go = ModelLibrary.Spawn(id, parent);
            if (go == null)
                return null;
            if (height > 0f)
            {
                var b = ModelLibrary.BoundsOf(id);
                go.transform.localScale = Vector3.one * (height / Mathf.Max(b.size.y, 0.01f));
            }
            go.transform.position = at;
            go.transform.rotation = Quaternion.Euler(0f, float.IsNaN(yawDeg) ? Range(0f, 360f) : yawDeg, 0f);
            Clip(go);
            return go;
        }

        private readonly Dictionary<Material, Material> _clipped = new();

        /// <summary>glTF materials in BLEND mode (leaves, twigs) drawn as alpha-clipped two-sided HDRP/Lit: sorted
        /// transparency under the water surface and through crowns glowed and swam.</summary>
        private void Clip(GameObject go)
        {
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
            {
                var mats = r.sharedMaterials;
                bool changed = false;
                for (int i = 0; i < mats.Length; i++)
                {
                    var m = mats[i];
                    if (m == null || m.renderQueue < 2500)
                        continue;
                    if (!_clipped.TryGetValue(m, out var hd))
                    {
                        hd = new Material(LeafTemplate) { name = m.name + " (clipped)" };
                        if (m.HasProperty("baseColorTexture") && m.GetTexture("baseColorTexture") is { } t)
                            hd.SetTexture("_BaseColorMap", t);
                        if (m.HasProperty("baseColorFactor"))
                            hd.SetColor("_BaseColor", m.GetColor("baseColorFactor"));
                        _clipped[m] = hd;
                    }
                    mats[i] = hd;
                    changed = true;
                }
                if (changed)
                    r.sharedMaterials = mats;
            }
        }

        /// <summary>The game's plant (Forest.Plant) with HDRP materials: leaves on the clipped translucent template, the
        /// cards' atlas cells baked into the UVs (FS/PlantLeaf picked them in the shader), wood with its scanned bark.</summary>
        private List<(Mesh Mesh, Material Material)>? HdPlant(string id, bool far = false)
        {
            if (far)
            {
                // far crowns: the leaf picture's small mips average the alpha away and the cards vanish at 0.45, leaving
                // bare branches; a low cutoff keeps the crown's mass
                if (_plants.TryGetValue(id + "|far", out var farDone))
                    return farDone;
                List<(Mesh, Material)>? farParts = null;
                if (HdPlant(id) is { } near)
                {
                    farParts = new();
                    foreach (var (mesh, mat) in near)
                    {
                        var m = mat;
                        if (mat.name.EndsWith(" leaves"))
                        {
                            m = new Material(mat) { name = mat.name + " far" };
                            HDMaterial.SetAlphaCutoff(m, 0.28f);
                            // the small mips mix the cards' black surround into the leaves: lift them back
                            m.SetColor("_BaseColor", mat.GetColor("_BaseColor") * 1.7f);
                        }
                        farParts.Add((mesh, m));
                    }
                }
                return _plants[id + "|far"] = farParts;
            }
            if (_plants.TryGetValue(id, out var done))
                return done;
            List<(Mesh, Material)>? parts = null;
            if (Forest.Plant(id) is { } src)
            {
                parts = new();
                foreach (var (mesh, m) in src)
                {
                    bool leaf = m.shader.name == "FS/PlantLeaf";
                    var hd = new Material(leaf ? LeafTemplate : BarkTemplate) { name = id + (leaf ? " leaves" : " wood"), enableInstancing = true };
                    if (m.HasProperty("_MainTex") && m.GetTexture("_MainTex") is { } tex)
                        hd.SetTexture("_BaseColorMap", tex);
                    else if (m.HasProperty("_Color"))
                        hd.SetColor("_BaseColor", m.GetColor("_Color"));
                    if (!leaf && m.HasProperty("_BarkNormal") && m.GetTexture("_BarkNormal") is { } nrm)
                        hd.SetTexture("_NormalMap", nrm);
                    var use = mesh;
                    if (leaf && m.HasProperty("_Photo") && m.GetFloat("_Photo") > 0.5f)
                        use = AtlasCells(mesh);
                    parts.Add((use, hd));
                }
            }
            return _plants[id] = parts;
        }

        /// <summary>FS/PlantLeaf's cell pick on the CPU: a card in the atlas's left half shows one of its 2x2 leaves,
        /// chosen by the card's random phase (vertex green).</summary>
        private static Mesh AtlasCells(Mesh mesh)
        {
            var copy = Instantiate(mesh);
            var uv = copy.uv;
            var col = copy.colors;
            if (col.Length != uv.Length)
                return copy;
            for (int i = 0; i < uv.Length; i++)
            {
                if (uv[i].x >= 0.5f)
                    continue;
                float pick = Mathf.Repeat(col[i].g * 7.31f + 0.13f, 1f);
                float k = Mathf.Floor(pick * 4f);
                var cell = new Vector2(k % 2f, Mathf.Floor(k * 0.5f));
                uv[i] = new Vector2((cell.x + uv[i].x * 2f) * 0.25f, (cell.y + uv[i].y) * 0.5f);
            }
            copy.uv = uv;
            return copy;
        }

        private bool PlacePlant(string id, Vector3 at, float height, Transform root)
        {
            var parts = HdPlant(id, new Vector2(at.x - _lake.StartPoint.x, at.z - _lake.StartPoint.z).magnitude > 90f);
            if (parts == null)
                return false;
            var go = new GameObject(id);
            go.transform.SetParent(root, false);
            go.transform.SetPositionAndRotation(at, Quaternion.Euler(0f, Range(0f, 360f), 0f));
            go.transform.localScale = Vector3.one * height;
            foreach (var (mesh, mat) in parts)
            {
                var part = new GameObject(mat.name);
                part.transform.SetParent(go.transform, false);
                part.AddComponent<MeshFilter>().sharedMesh = mesh;
                part.AddComponent<MeshRenderer>().sharedMaterial = mat;
            }
            return true;
        }

        private static float Top(GameObject go)
        {
            float top = float.MinValue;
            foreach (var r in go.GetComponentsInChildren<Renderer>())
                top = Mathf.Max(top, r.bounds.max.y);
            return top;
        }

        private static float Bottom(GameObject go)
        {
            float bottom = float.MaxValue;
            foreach (var r in go.GetComponentsInChildren<Renderer>())
                bottom = Mathf.Min(bottom, r.bounds.min.y);
            return bottom;
        }

        /// <summary>The map's water: its shallow and deep colours and clarity (LocationData) as HDRP Water's refraction,
        /// scattering and absorption.</summary>
        private void SetWaterLook()
        {
            var loc = _lake.Location;
            var shallow = new Color(loc.WaterShallowColor.R, loc.WaterShallowColor.G, loc.WaterShallowColor.B);
            var deep = new Color(loc.WaterDeepColor.R, loc.WaterDeepColor.G, loc.WaterDeepColor.B);
            // the map's colours are the look from above (body colour); HDRP wants the light that comes back through it
            Water.refractionColor = new Color(Mathf.Min(shallow.r * 2.4f, 1f), Mathf.Min(shallow.g * 2.4f, 1f), Mathf.Min(shallow.b * 2.4f, 1f));
            Water.scatteringColor = Color.Lerp(deep, shallow, 0.6f) * 1.5f;
            Water.absorptionDistance = Mathf.Clamp(loc.WaterClarity, 1f, 8f);
            Water.caustics = true;
            Debug.Log($"BENCH water: shallow {shallow}, deep {deep}, clarity {loc.WaterClarity} m");
        }

        /// <summary>A light preset: the sun's height and bearing, clouds, fog/mist, the wind on the water.</summary>
        private void Apply(string preset)
        {
            var p = Volume.profile;
            p.TryGet<VolumetricClouds>(out var clouds);
            p.TryGet<Fog>(out var fog);
            p.TryGet<Exposure>(out var exposure);
            p.TryGet<PhysicallyBasedSky>(out var sky);
            // (elevation, azimuth from north, lux, cloud preset, fog mean free path, mist height, wind km/h)
            var (elev, azim, lux, cloud, freePath, mist, wind) = preset switch
            {
                "dawn" => (4f, 80f, 120000f, VolumetricClouds.CloudPresets.Sparse, 90f, 6f, 3f),
                "overcast" => (38f, 160f, 120000f, VolumetricClouds.CloudPresets.Overcast, 900f, 40f, 22f),
                "sunset" => (3f, 285f, 120000f, VolumetricClouds.CloudPresets.Cloudy, 1500f, 40f, 8f),
                "night" => (32f, 200f, 0.4f, VolumetricClouds.CloudPresets.Sparse, 1200f, 40f, 4f),
                _ => (52f, 190f, 120000f, VolumetricClouds.CloudPresets.Sparse, 1600f, 60f, 12f),
            };
            Sun.transform.rotation = Quaternion.Euler(elev, azim + 180f, 0f);
            Sun.intensity = lux;
            Sun.color = preset == "night" ? new Color(0.62f, 0.72f, 1f) : Color.white;
            if (clouds != null)
                clouds.cloudPreset = cloud;
            if (sky != null)
                sky.aerosolDensity.value = preset switch { "dawn" => 0.2f, "overcast" => 0.25f, "sunset" => 0.15f, _ => 0.15f };
            if (fog != null)
            {
                fog.meanFreePath.value = freePath;
                fog.maximumHeight.value = mist;
            }
            if (exposure != null)
                exposure.compensation.value = preset == "night" ? 1.5f : 0.8f;
            Water.largeWindSpeed = wind;
            Water.ripplesWindSpeed = Mathf.Clamp(wind * 0.6f, 1f, 15f);
            Debug.Log($"BENCH preset {preset}: sun {elev} deg, {lux} lux, clouds {cloud}, fog {freePath} m, wind {wind} km/h");
        }
    }

    /// <summary>The benchmark's map and the square the terrain covers (shared by the editor setup and the run).</summary>
    public static class BenchmarkSite
    {
        public const string LocationPath = "res://data/locations/jezioro.tres";

        public static Lake MakeLake()
        {
            Compat.DataStore.Root = System.IO.Path.Combine(Application.streamingAssetsPath, "data");
            var location = Compat.DataStore.Load<LocationData>(LocationPath)!;
            var terrain = LakeTerrain.Load(Application.streamingAssetsPath, location.ResourcePath);
            location.ScaleWorld(terrain?.Scale ?? 1f);
            return new Lake(location, terrain);
        }

        /// <summary>The play area and 160 m of forest and rim round it.</summary>
        public static (float X0, float Z0, float X1, float Z1) Bounds(Lake lake) =>
            (lake.XMin - 160f, lake.ZMin - 160f, lake.XMax + 160f, lake.ZMax + 160f);
    }
}

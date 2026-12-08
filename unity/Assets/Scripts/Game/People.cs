using System.Collections.Generic;
using System.Linq;
using FishingSim.Data;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;

namespace FishingSim.Game
{
    /// <summary>
    /// One villager: a MakeHuman character (assets/characters/mh_*.glb, the Quaternius skeleton) dressed in its
    /// pictures (the model's .json: albedo, normal, ambient occlusion, cut-out hair), playing the shared animations
    /// (anims_male/anims_female.glb: idle, talk, fold arms, farm work, chopping, sitting, walking).
    /// </summary>
    public sealed class Person : MonoBehaviour
    {
        private static readonly Dictionary<string, Dictionary<string, AnimationClip>> Clips = new();
        private static readonly Dictionary<string, Material> Mats = new();

        public string Sex { get; private set; } = "M";
        private Animation? _legacy;
        private Animator? _animator;
        private PlayableGraph _graph;
        private AnimationClipPlayable _playable;
        private AnimationClip? _clip;

        [System.Serializable]
        private sealed class Look
        {
            public string sex = "M";
            public float pelvis_scale = 1f;
        }

        public static Person? Create(string model, Transform parent, Vector3 at, float yaw, string anim)
        {
            var go = ModelLibrary.Spawn("characters/" + model);
            if (go == null)
                return null;
            var holder = new GameObject("Villager " + model);
            holder.transform.SetParent(parent, false);
            holder.transform.SetPositionAndRotation(at, Quaternion.Euler(0f, yaw, 0f));
            go.transform.SetParent(holder.transform, false);
            var p = holder.AddComponent<Person>();
            var json = ModelLibrary.Json("characters/" + model);
            var look = json != null ? JsonUtility.FromJson<Look>(json) : new Look();
            p.Sex = look.sex;
            Dress(go, model, json);
            if (model == Fisherman)
                Fishermen(go, Mathf.RoundToInt(at.x * 7.3f) * 7919 + Mathf.RoundToInt(at.z * 3.1f));
            else
                Tint(go, model, Mathf.RoundToInt(at.x * 7.3f) * 7919 + Mathf.RoundToInt(at.z * 3.1f));
            p.Setup(go);
            p.Play(anim);
            return p;
        }

        private static AnimationClip? ClipFor(string sex, string name)
        {
            string file = sex == "F" ? "anims_female" : "anims_male";
            if (!Clips.TryGetValue(file, out var clips))
            {
                clips = new Dictionary<string, AnimationClip>();
                // the clips glTFast made (legacy) on the loaded animations file
                if (ModelLibrary.Template("characters/" + file) is { } t)
                    foreach (var anim in t.GetComponentsInChildren<Animation>(true))
                        foreach (AnimationState state in anim)
                            if (state.clip != null)
                                clips[state.clip.name] = state.clip;
                if (clips.Count > 0)
                    Clips[file] = clips;
            }
            return clips.TryGetValue(name, out var clip) ? clip : clips.Values.FirstOrDefault(c => c.name.Contains(name));
        }

        private void Setup(GameObject model)
        {
            var probe = ClipFor(Sex, "Idle_Loop");
            if (probe != null && probe.legacy)
            {
                // on the same node as in the animations file (the clips' paths start there)
                var host = model.transform;
                if (ModelLibrary.Template(Sex == "F" ? "characters/anims_female" : "characters/anims_male") is { } t
                    && t.GetComponentInChildren<Animation>(true) is { } src && src.transform != t.transform
                    && ModelLibrary.Find(model.transform, src.name) is { } same)
                    host = same;
                _legacy = host.GetComponent<Animation>() ?? host.gameObject.AddComponent<Animation>();
                _legacy.cullingType = AnimationCullingType.BasedOnRenderers;
            }
            else
            {
                _animator = model.AddComponent<Animator>();
                _animator.cullingMode = AnimatorCullingMode.CullCompletely;
                _graph = PlayableGraph.Create("Villager");
                _graph.SetTimeUpdateMode(DirectorUpdateMode.GameTime);
            }
        }

        public void Play(string name)
        {
            var clip = ClipFor(Sex, name) ?? ClipFor(Sex, "Idle_Loop");
            if (clip == null || clip == _clip)
                return;
            _clip = clip;
            if (_legacy != null)
            {
                if (_legacy.GetClip(clip.name) == null)
                    _legacy.AddClip(clip, clip.name);
                _legacy.wrapMode = WrapMode.Loop;
                _legacy.CrossFade(clip.name, 0.3f);
                return;
            }
            if (_animator == null)
                return;
            if (_playable.IsValid())
                _playable.Destroy();
            _playable = AnimationClipPlayable.Create(_graph, clip);
            var output = AnimationPlayableOutput.Create(_graph, "Anim", _animator);
            output.SetSourcePlayable(_playable);
            _playable.SetTime(Random.value * clip.length);
            _graph.Play();
        }

        private void Update()
        {
            // the playables path does not loop by itself
            if (_clip != null && _playable.IsValid() && _playable.GetTime() > _clip.length)
                _playable.SetTime(_playable.GetTime() % Mathf.Max(_clip.length, 0.01f));
        }

        private void OnDestroy()
        {
            if (_graph.IsValid())
                _graph.Destroy();
        }

        // ------------------------------------------------------------------ clothes and skin
        [System.Serializable]
        private sealed class Slot
        {
            public float roughness_value = 0.7f;
            public string[] albedo = System.Array.Empty<string>();
            public string normal = "";
            public string ao = "";
            public bool alpha;
        }

        private static Texture2D? Picture(string name, bool linear = false) => string.IsNullOrEmpty(name) ? null
            : ModelLibrary.Picture("characters/textures/" + name, linear, !linear && IsCloth(name) ? ClothGrade : null);

        /// <summary>Clothes, hats and shoes of the MakeHuman models, toned down as they are read (CharacterAsset).</summary>
        private static bool IsCloth(string name) =>
            name.StartsWith("mh_") && (name.EndsWith("_outfit_a") || name.EndsWith("_hat_a") || name.EndsWith("_shoes_a"));

        private const float ClothSaturation = 0.6f, ClothKnee = 0.35f, ClothWhite = 0.62f;

        /// <summary>Worn, dyed cloth instead of fresh catalogue colours: saturation down, highlights rolled off.</summary>
        private static void ClothGrade(Color32[] px)
        {
            for (int i = 0; i < px.Length; i++)
            {
                float r = px[i].r / 255f, g = px[i].g / 255f, b = px[i].b / 255f;
                float y = 0.2126f * r + 0.7152f * g + 0.0722f * b;
                float yk = y <= ClothKnee ? y : ClothKnee + (ClothWhite - ClothKnee) * (1f - Mathf.Exp(-(y - ClothKnee) / (ClothWhite - ClothKnee)));
                float k = y > 1e-4f ? yk / y : 1f;
                px[i].r = (byte)Mathf.Clamp((y + (r - y) * ClothSaturation) * k * 255f + 0.5f, 0f, 255f);
                px[i].g = (byte)Mathf.Clamp((y + (g - y) * ClothSaturation) * k * 255f + 0.5f, 0f, 255f);
                px[i].b = (byte)Mathf.Clamp((y + (b - y) * ClothSaturation) * k * 255f + 0.5f, 0f, 255f);
            }
        }

        // People.HairColours / SkinTints of the Godot game: the MakeHuman hair pictures are neutral grey, tinted per person
        private static readonly Color[] HairColours =
        {
            new(0.3f, 0.2f, 0.13f), new(0.48f, 0.33f, 0.19f), new(0.86f, 0.72f, 0.48f), new(0.74f, 0.6f, 0.38f),
            new(0.16f, 0.13f, 0.11f), new(0.58f, 0.3f, 0.15f), new(0.62f, 0.5f, 0.32f),
        };
        private static readonly Color[] SkinTints =
        {
            new(1f, 1f, 1f), new(1.04f, 1.0f, 0.97f), new(0.96f, 0.9f, 0.85f), new(0.9f, 0.82f, 0.74f), new(1.02f, 0.96f, 0.93f),
        };

        /// <summary>The user's Meshy fisherman (the angler's own body, rigged on the villagers' skeleton): the trades' keepers.</summary>
        public const string Fisherman = "player_angler";

        /// <summary>
        /// The fisherman as a whole man: his Meshy body and forearms with fists (the first-person MakeHuman hands and
        /// sleeves hidden), each keeper's clothes a little differently faded or darker.
        /// </summary>
        private static void Fishermen(GameObject go, int seed)
        {
            var rng = new System.Random(seed);
            float shade = 0.82f + (float)rng.NextDouble() * 0.22f;
            var tint = new Color(shade * (0.97f + (float)rng.NextDouble() * 0.06f), shade, shade * (0.95f + (float)rng.NextDouble() * 0.08f));
            var block = new MaterialPropertyBlock();
            foreach (var r in go.GetComponentsInChildren<Renderer>(true))
            {
                string n = r.gameObject.name;
                if (n.StartsWith("Arms") && !n.StartsWith("Arms_Meshy"))
                {
                    r.enabled = false;
                    continue;
                }
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                    if (mats[i] != null && mats[i].name.EndsWith("/body"))
                    {
                        block.Clear();
                        block.SetColor("_Color", tint);
                        r.SetPropertyBlock(block, i);
                    }
            }
        }

        /// <summary>This person's hair colour and skin tint on the shared materials (per-renderer property blocks).</summary>
        private static void Tint(GameObject go, string model, int seed)
        {
            var rng = new System.Random(seed);
            var hair = model == "mh_male_old" ? new Color(0.78f, 0.77f, 0.74f) : HairColours[rng.Next(HairColours.Length)];
            var skin = SkinTints[rng.Next(SkinTints.Length)];
            var block = new MaterialPropertyBlock();
            foreach (var r in go.GetComponentsInChildren<Renderer>())
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                {
                    if (mats[i] == null)
                        continue;
                    string slot = mats[i].name.Substring(mats[i].name.LastIndexOf('/') + 1);
                    Color? c = slot switch
                    {
                        "hair1" or "hair2" or "brows" => hair,
                        "skin" => skin,
                        _ => null,
                    };
                    if (c == null)
                        continue;
                    block.Clear();
                    block.SetColor("_Color", c.Value);
                    r.SetPropertyBlock(block, i);
                }
            }
        }

        public static void DressModel(GameObject go, string model, string? json)
        {
            Dress(go, model, json);
            // the angler's own hands: FirstPersonBody's SkinTint (the MakeHuman skin pictures are pale)
            if (model == "player_angler")
            {
                var block = new MaterialPropertyBlock();
                foreach (var r in go.GetComponentsInChildren<Renderer>())
                {
                    var mats = r.sharedMaterials;
                    for (int i = 0; i < mats.Length; i++)
                        if (mats[i] != null && mats[i].name.EndsWith("/skin"))
                        {
                            block.Clear();
                            block.SetColor("_Color", new Color(0.86f, 0.74f, 0.64f));
                            r.SetPropertyBlock(block, i);
                        }
                }
            }
        }

        /// <summary>Gives each surface its material from the model's json (slots: skin, eye, hair1, outfit, shoes, hat...).</summary>
        private static void Dress(GameObject go, string model, string? json)
        {
            if (json == null)
                return;
            var slots = Newtonsoft.Json.Linq.JObject.Parse(json)["materials"] as Newtonsoft.Json.Linq.JObject;
            if (slots == null)
                return;
            var shader = Shader.Find("FS/LitTex");
            if (shader == null)
                return;
            foreach (var r in go.GetComponentsInChildren<Renderer>())
            {
                var mats = r.sharedMaterials;
                for (int i = 0; i < mats.Length; i++)
                {
                    string slotName = mats[i] != null ? mats[i].name.Replace(" (Instance)", "").Trim() : "";
                    if (slots[slotName] is not { } token)
                        continue;
                    string key = model + "/" + slotName;
                    if (!Mats.TryGetValue(key, out var m))
                    {
                        var slot = token.ToObject<Slot>() ?? new Slot();
                        m = new Material(shader) { name = key };
                        if (Picture(slot.albedo.FirstOrDefault() ?? "") is { } a)
                            m.SetTexture("_MainTex", a);
                        if (Picture(slot.normal, true) is { } n)
                        {
                            m.SetTexture("_BumpMap", n);
                            m.SetFloat("_BumpScale", slotName == "skin" ? 0.6f : 1f);
                        }
                        if (Picture(slot.ao, true) is { } o)
                        {
                            // baked contact shade: the sky's light fully, the sun's by AOLightAffect (0.45, skin 0.7)
                            m.SetTexture("_AOMap", o);
                            m.SetFloat("_AOStrength", 1f);
                            m.SetFloat("_AOLight", slotName == "skin" ? 0.7f : 0.45f);
                        }
                        m.SetFloat("_Glossiness", Mathf.Clamp01(1f - slot.roughness_value));
                        if (slot.alpha)
                        {
                            m.SetFloat("_Cutoff", 0.4f);
                            m.SetFloat("_Cull", 0f);
                        }
                        // CharacterAsset.MaterialFor's look per slot
                        switch (slotName)
                        {
                            case "skin":
                                m.SetFloat("_Rim", 0.18f); m.SetFloat("_RimTint", 0.25f); m.SetFloat("_Spec", 0.42f);
                                if (slot.roughness_value >= 0.69f && slot.roughness_value <= 0.71f)
                                    m.SetFloat("_Glossiness", 0.45f);
                                break;
                            case "hair1" or "hair2":
                                m.SetFloat("_Cull", 0f); m.SetFloat("_Rim", 0.25f); m.SetFloat("_RimTint", 0.8f);
                                break;
                            case "outfit":
                                m.SetFloat("_Cull", 0f); m.SetFloat("_Rim", 0.12f); m.SetFloat("_RimTint", 0.55f); m.SetFloat("_Spec", 0.2f);
                                break;
                            case "eye":
                                m.SetColor("_Color", new Color(0.72f, 0.72f, 0.72f)); m.SetFloat("_Spec", 0.8f); m.SetFloat("_Clearcoat", 1f);
                                break;
                            case "body":
                                // the player's Meshy body: two-sided like Meshy's material, no rim (FirstPersonBody)
                                m.SetFloat("_Cull", 0f);
                                break;
                            case "shoes" or "hat":
                                m.SetFloat("_Rim", 0.2f); m.SetFloat("_RimTint", 0.6f);
                                if (slotName == "hat")
                                    m.SetFloat("_Cull", 0f);
                                break;
                        }
                        Mats[key] = HdLook.Ready(m);
                    }
                    mats[i] = m;
                }
                r.sharedMaterials = mats;
            }
        }
    }

    /// <summary>
    /// The village's people (World/Props/People + Wanderer): a keeper in front of every trade, villagers at their
    /// spots (farm work, chopping, talking), two by the village fire, and walkers going between the square, the well and
    /// the houses by day (home and hidden at night).
    /// </summary>
    public sealed class People : MonoBehaviour
    {
        private static readonly string[] Men = { "mh_male_worker", "mh_male_casual", "mh_male_denim", "mh_male_old" };
        private static readonly string[] Women = { "mh_female_casual", "mh_female_middle" };

        private sealed class Walker
        {
            public Person P = null!;
            public List<Vector3> Stops = new();
            public int Next;
            public float Wait, Stuck, Walking;
            public int Side = 1;
        }

        private readonly List<Walker> _walkers = new();
        private readonly List<Vector3> _standing = new();
        private Lake _lake = null!;
        private Walkmap? _walk;
        private List<(Vector3 At, float Radius)> _solids = new();

        /// <summary>Ground a person may stand on: dry land, outside the walls.</summary>
        private bool Standable(Vector3 p)
        {
            if (!_lake.IsWalkable(p.x, p.z, 0f) || _lake.HeightAt(p.x, p.z) <= 0.3f || _walk != null && _walk.IsBlocked(p.x, p.z))
                return false;
            foreach (var (at, r) in _solids)
            {
                float dx = p.x - at.x, dz = p.z - at.z;
                if (dx * dx + dz * dz < (r + 0.25f) * (r + 0.25f))
                    return false;
            }
            return true;
        }

        /// <summary>The nearest standable point to <paramref name="at"/> (a spiral of 0.5 m steps), clear of the others.</summary>
        private Vector3 Clear(Vector3 at, float apart = 0.9f)
        {
            for (int ring = 0; ring < 14; ring++)
                for (int k = 0; k < Mathf.Max(1, ring * 6); k++)
                {
                    float a = k * Mathf.PI * 2f / Mathf.Max(1, ring * 6);
                    var p = at + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * (ring * 0.5f);
                    if (!Standable(p))
                        continue;
                    bool crowded = false;
                    foreach (var o in _standing)
                        if ((o.x - p.x) * (o.x - p.x) + (o.z - p.z) * (o.z - p.z) < apart * apart)
                            crowded = true;
                    if (crowded)
                        continue;
                    p.y = FeetAt(p);
                    _standing.Add(p);
                    return p;
                }
            at.y = FeetAt(at);
            return at;
        }

        private float FeetAt(Vector3 p)
        {
            float h = _lake.HeightAt(p.x, p.z);
            return _walk != null ? Mathf.Max(h, _walk.FloorAt(p.x, p.z)) : h;
        }

        public void Build(Lake lake, Village village, Camp camp)
        {
            foreach (Transform c in transform)
                Destroy(c.gameObject);
            _walkers.Clear();
            _standing.Clear();
            _lake = lake;
            _walk = village.Walk.Count > 0 ? village.Walk : null;
            _solids = village.Solids;
            var rng = new System.Random(lake.Location.SeedKey.GetHashCode() & 0xffff);
            string Pick(bool woman) => woman ? Women[rng.Next(Women.Length)] : Men[rng.Next(Men.Length)];
            var plaza = new Vector3(lake.Location.PlazaCenter.X, 0f, lake.Location.PlazaCenter.Y);
            float Yaw(Vector3 from, Vector3 to)
            {
                var d = to - from;
                d.y = 0f;
                return Quaternion.LookRotation(d.sqrMagnitude > 0.1f ? d : Vector3.forward).eulerAngles.y;
            }
            // keepers in front of the trades (outside the model's walls), facing the square: fishermen (the user's
            // Meshy fisherman, detailed to the stitches), the MakeHuman people only without his model; no folded arms for
            // him (his rig puts the hands into the chest in that pose)
            bool fishermen = ModelLibrary.Has("characters/" + Person.Fisherman);
            foreach (var d in village.Doors)
            {
                var at = Clear(d.At, 1.4f);
                if (fishermen)
                    Person.Create(Person.Fisherman, transform, at, Yaw(at, plaza), rng.NextDouble() < 0.5 ? "Idle_Talking_Loop" : "Idle_Loop");
                else
                    Person.Create(Pick(rng.NextDouble() < 0.3), transform, at, Yaw(at, plaza), rng.NextDouble() < 0.5 ? "Idle_Talking_Loop" : "Idle_FoldArms_Loop");
            }
            // villagers at their spots
            string[] work = { "Farm_Watering", "TreeChopping_Loop", "Idle_Loop", "Farm_Harvest", "Idle_Talking_Loop" };
            foreach (var spec in lake.Specs.Where(s => s.Kind == BuildingKind.Villager))
            {
                var at = Clear(new Vector3(spec.Position.X, 0f, spec.Position.Y));
                Person.Create(Pick(rng.NextDouble() < 0.4), transform, at, (float)rng.NextDouble() * 360f, work[rng.Next(work.Length)]);
            }
            // two sit by the village fire
            if (camp.Fires.Count > 1)
            {
                var fire = camp.Fires[1].transform.position;
                foreach (float a in new[] { 0.6f, 2.5f })
                {
                    var at = fire + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * 1.7f;
                    _standing.Add(at);
                    Person.Create(Pick(a > 1f), transform, at, Yaw(at, fire), "Sitting_Idle_Loop");
                }
                camp.Fires[1].BurnUntil = float.MaxValue;   // the village keeps its hearth going
            }
            // walkers: each its own spot on the square, the houses' and trades' doors (a step out from the keepers), the well
            var places = new List<Vector3>();
            foreach (var spec in lake.Specs)
            {
                if (spec.IsDwelling || spec.IsFunctional)
                {
                    var door = spec.DoorPoint(lake.Location.PlazaCenter);
                    var out1 = new Vector3(door.X, 0f, door.Y);
                    var from = new Vector3(spec.Position.X, 0f, spec.Position.Y);
                    places.Add(out1 + (out1 - from).normalized * 1.4f);
                }
                else if (spec.Kind == BuildingKind.Well)
                {
                    var from = new Vector3(spec.Position.X, 0f, spec.Position.Y);
                    places.Add(from + (plaza - from).normalized * 2.2f);
                }
            }
            places.RemoveAll(p => !Standable(p));
            int walkers = Mathf.Min(4, places.Count);
            for (int i = 0; i < walkers; i++)
            {
                float a = (float)rng.NextDouble() * Mathf.PI * 2f, r = 2.5f + (float)rng.NextDouble() * 3.5f;
                var square = plaza + new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a)) * r;
                var stops = new List<Vector3> { square };
                for (int k = 0; k < 3; k++)
                    stops.Add(places[rng.Next(places.Count)] + new Vector3((float)rng.NextDouble() - 0.5f, 0f, (float)rng.NextDouble() - 0.5f));
                // each starts somewhere else along its round
                int first = i % stops.Count;
                var start = Clear(stops[first], 1.2f);
                var person = Person.Create(Pick(rng.NextDouble() < 0.45), transform, start, (float)rng.NextDouble() * 360f, "Idle_Loop");
                if (person != null)
                    _walkers.Add(new Walker
                    {
                        P = person, Stops = stops, Next = (first + 1) % stops.Count, Wait = 2f + (float)rng.NextDouble() * 14f,
                        Side = rng.Next(2) == 0 ? 1 : -1,
                    });
            }
        }

        private static readonly float[] Turns = { 0f, 30f, 60f, 90f, 120f, 150f };

        public void Tick(float dt, float hour)
        {
            bool day = hour > 6.5f && hour < 20.5f;
            foreach (var w in _walkers)
            {
                w.P.gameObject.SetActive(day);
                if (!day)
                    continue;
                if (w.Wait > 0f)
                {
                    w.Wait -= dt;
                    w.P.Play("Idle_Loop");
                    continue;
                }
                var t = w.P.transform;
                var target = w.Stops[w.Next];
                var to = target - t.position;
                to.y = 0f;
                w.Walking += dt;
                // there, or given up (blocked for 4 s, or far longer on the way than the distance needs)
                if (to.magnitude < 0.6f || w.Stuck > 4f || w.Walking > 90f)
                {
                    w.Next = (w.Next + 1) % w.Stops.Count;
                    w.Wait = to.magnitude < 0.6f ? 6f + Random.value * 24f : 0.5f;
                    w.Stuck = w.Walking = 0f;
                    continue;
                }
                // steer round walls and water: the first free heading from the straight one, turning to its own side first
                var dir = to.normalized;
                float stepLen = Mathf.Min(1.15f * dt, to.magnitude);
                Vector3? chosen = null;
                foreach (float turn in Turns)
                {
                    for (int n = 0; n < (turn == 0f ? 1 : 2); n++)
                    {
                        int sign = n == 0 ? w.Side : -w.Side;
                        var d = Quaternion.Euler(0f, turn * sign, 0f) * dir;
                        if (Standable(t.position + d * 0.7f) && Standable(t.position + d * stepLen))
                        {
                            chosen = d;
                            if (turn >= 90f)
                                w.Side = sign;   // keep going round the same way
                            break;
                        }
                    }
                    if (chosen != null)
                        break;
                }
                if (chosen is not { } go)
                {
                    w.Stuck += dt;
                    w.P.Play("Idle_Loop");
                    continue;
                }
                w.Stuck = Mathf.Max(0f, w.Stuck - dt);
                w.P.Play("Walk_Loop");
                var p = t.position + go * stepLen;
                float feet = FeetAt(p);
                p.y = Mathf.Abs(feet - t.position.y) < 0.45f ? feet : _lake.HeightAt(p.x, p.z);
                t.SetPositionAndRotation(p, Quaternion.Slerp(t.rotation, Quaternion.LookRotation(go), 1f - Mathf.Exp(-dt * 6f)));
            }
        }
    }
}

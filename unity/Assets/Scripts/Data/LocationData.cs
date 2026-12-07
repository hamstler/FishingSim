using System.Linq;
using FishingSim.Compat;

namespace FishingSim.Data;

/// <summary>A fishing spot: bed shape (depth under the bobber) and which species live there.</summary>
[GlobalClass]
public partial class LocationData : Resource
{
    [Export] public string DisplayName { get; set; } = "Jezioro";

    /// <summary>The name the map's random features were drawn from before the fisheries got their Fishfold names
    /// (0.14): terrain, camps, anglers and villagers stay as they were. Empty = the display name.</summary>
    [Export] public string SeedName { get; set; } = "";

    /// <summary>What the map's generators seed from.</summary>
    public string SeedKey => SeedName.Length > 0 ? SeedName : DisplayName;
    [Export(PropertyHint.MultilineText)] public string Description { get; set; } = "";
    [Export] public int RequiredLevel { get; set; } = 1;

    // Outline: an ellipse around (0, OutlineCz).
    [Export] public float OutlineCz { get; set; } = -75f;
    [Export] public float OutlineRx { get; set; } = 120f;
    [Export] public float OutlineRz { get; set; } = 77f;

    // Bed shape.
    /// <summary>Metres of depth gained per metre out from the pier end.</summary>
    [Export] public float Slope { get; set; } = 0.15f;
    [Export] public float MaxDepth { get; set; } = 8f;
    [Export] public Vector2 HolePos { get; set; } = new(12, -40);
    [Export] public float HoleDepth { get; set; } = 4f;
    [Export] public float HoleRadius { get; set; } = 9f;
    [Export] public Vector2 BarPos { get; set; } = new(-8, -22);
    [Export] public float BarHeight { get; set; } = 1.5f;
    [Export] public float BarRadius { get; set; } = 6f;

    /// <summary>Species name -> abundance multiplier (a missing species is not present).</summary>
    [Export] public Dictionary Abundance { get; set; } = new();

    // --- look: terrain palette and water ---
    [Export] public Color GrassColor { get; set; } = new(0.26f, 0.42f, 0.15f);
    [Export] public Color DarkGrassColor { get; set; } = new(0.14f, 0.28f, 0.11f);
    [Export] public Color SandColor { get; set; } = new(0.55f, 0.48f, 0.32f);
    [Export] public Color PathColor { get; set; } = new(0.45f, 0.36f, 0.24f);
    [Export] public Color WaterShallowColor { get; set; } = new(0.04f, 0.26f, 0.26f);
    [Export] public Color WaterDeepColor { get; set; } = new(0.01f, 0.07f, 0.11f);

    /// <summary>Extra fog density (mist over marshes, haze in the mountains).</summary>
    [Export] public float FogBoost { get; set; }

    // --- shape of the water beyond the main ellipse (what makes each lake one of a kind) ---
    /// <summary>1 = round ellipse; larger = more rectangular (fish ponds with dikes).</summary>
    [Export] public float Squareness { get; set; } = 1f;

    /// <summary>Extra bays and arms joined to the lake: "centreX,centreZ,radiusX,radiusZ".</summary>
    [Export] public string[] Lobes { get; set; } = System.Array.Empty<string>();

    /// <summary>Islands: "centreX,centreZ,radius".</summary>
    [Export] public string[] Islands { get; set; } = System.Array.Empty<string>();

    /// <summary>Landmarks far from the village: "kind,x,z[,yaw]" (tower, chapel, stilthouse, dike, waterfall, rocks).</summary>
    [Export] public string[] Landmarks { get; set; } = System.Array.Empty<string>();

    /// <summary>Parsed numbers of a comma-separated entry (invariant culture).</summary>
    public static float[] Numbers(string entry) => entry.Split(',').Select(p => p.Trim())
        .Select(p => float.TryParse(p, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var v) ? v : float.NaN)
        .Where(v => !float.IsNaN(v)).ToArray();

    /// <summary>The lake's own water temperature in degrees Celsius (a mountain lake is cold, a pond warm).</summary>
    [Export] public float WaterTemperature { get; set; } = 18f;

    /// <summary>How many metres into the water you can see (clear mountain lake ~6, murky marsh ~1.5).</summary>
    [Export] public float WaterClarity { get; set; } = 3f;

    /// <summary>Multiplier for how tall the surrounding hills are.</summary>
    [Export] public float HillScale { get; set; } = 1f;
    /// <summary>Local shoreline summits in world metres (X, elevation, Z).</summary>
    [Export] public Vector3 BankSummit { get; set; }
    [Export] public Vector3 SecondBankSummit { get; set; }
    [Export] public Vector2 ShoreMix { get; set; } = new(0.18f, 0.15f);

    public float BankRelief(float x, float z)
    {
        static float Dome(Vector3 peak, float dx, float dz)
        {
            if (peak.Y <= 0f) return 0f;
            float radius = 9f + peak.Y * 1.3f;
            float u = (dx - peak.X) / radius, v = (dz - peak.Z) / (radius * 1.35f);
            float t = System.MathF.Max(0f, 1f - u * u - v * v);
            return peak.Y * t * t;
        }
        return Dome(BankSummit, x, z) + Dome(SecondBankSummit, x, z);
    }

    /// <summary>
    /// How the village is built: "timber" (half-timbered plaster, thatch), "farm" (painted board houses, clay tiles),
    /// "fishing" (weathered boards, wooden shingles), "mountain" (log cabins with turf roofs). See BuildingFactory.Style.
    /// </summary>
    [Export] public string VillageStyle { get; set; } = "timber";

    /// <summary>Main streets of the village ("x1,z1,x2,z2"): every door gets a short path to the nearest street.</summary>
    [Export] public string[] Streets { get; set; } = System.Array.Empty<string>();

    /// <summary>Height (m) of the mountains that close the map in (they rise behind a dense forest at the map's edge).</summary>
    [Export] public float RimHeight { get; set; } = 60f;

    /// <summary>Height (m) above which the mountains are snowy, and above which bare rock shows through.</summary>
    [Export] public float SnowLine { get; set; } = 26f;

    [Export] public float RockLine { get; set; } = 10.5f;

    // --- the view beyond the map (Game/Backdrop) ---
    /// <summary>
    /// The far land round the map, as its loading picture shows it: "kind,angle,distance,height,width" per range;
    /// angle in degrees from the start view (negative = left), distance and size in metres; kinds forest, hills (moor),
    /// pasture, rock, limestone, snow, mesa, low.
    /// </summary>
    [Export] public string[] Backdrop { get; set; } = System.Array.Empty<string>();

    /// <summary>Height (m) of the wooded foothills that close the lake in beyond the map.</summary>
    [Export] public float BackdropBase { get; set; } = 30f;

    /// <summary>Which way the angler looks at the start (degrees, 0 = +Z, 90 = +X); 999 = towards the lake's middle.</summary>
    [Export] public float StartYaw { get; set; } = 999f;

    /// <summary>
    /// Where the loading picture is seen from, "x,z,yaw" (the raster's metres, yaw in degrees, 0 = +Z): the backdrop's
    /// ranges stand round it and the menu's pictures are taken there; empty = the start.
    /// </summary>
    [Export] public string Viewpoint { get; set; } = "";

    // --- look: vegetation ---
    /// <summary>Overall amount of trees (1 = the default forest).</summary>
    [Export] public float TreeDensity { get; set; } = 1f;

    /// <summary>Tree kind ("spruce", "oak", "birch", "pine", "willow") -> relative share.</summary>
    [Export] public Dictionary TreeMix { get; set; } = new();
    [Export] public float BushDensity { get; set; } = 1f;
    [Export] public float FlowerDensity { get; set; } = 1f;
    [Export] public float ReedDensity { get; set; } = 1f;
    /// <summary>Authored shoreline reed beds as "x,z,halfWidth" in metres.</summary>
    [Export] public string[] ReedBanks { get; set; } = System.Array.Empty<string>();
    [Export] public float RockDensity { get; set; } = 1f;

    /// <summary>Water lilies and pondweed on the shallows (warm, still water: many; a cold mountain lake: few).</summary>
    [Export] public float LilyDensity { get; set; } = 1f;

    // --- village ---
    /// <summary>Where the paths meet; buildings face this point.</summary>
    [Export] public Vector2 PlazaCenter { get; set; } = new(0, 28);

    /// <summary>One entry per building or prop: "kind,x,z" (see <see cref="BuildingSpec"/>).</summary>
    [Export] public string[] Buildings { get; set; } = System.Array.Empty<string>();

    public float TreeShare(string kind) =>
        TreeMix.TryGetValue(kind, out var v) ? v.AsSingle() : 0f;

    /// <summary>The world scale already applied to this location's placed features (1 = as authored).</summary>
    public float AppliedWorldScale = 1f;

    /// <summary>
    /// Shrinks (or restores) the location's placed features to a terrain read at <paramref name="scale"/> about the
    /// pier: the square, landmarks, reed banks, islands, bays and the procedural outline move with the ground; the
    /// village keeps its own layout (houses and streets move with the square, unscaled, so nothing overlaps).
    /// Idempotent: a second call with the same scale changes nothing.
    /// </summary>
    public void ScaleWorld(float scale)
    {
        float f = scale / AppliedWorldScale;
        if (System.MathF.Abs(f - 1f) < 1e-5f)
            return;
        AppliedWorldScale = scale;
        static string Fmt(float v) => v.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture);
        // "kind,a,b,..." or "a,b,...": the numbers at the given positions (after the kind) scaled or shifted
        static string Edit(string entry, bool kind, System.Func<int, float, float> change)
        {
            var parts = entry.Split(',');
            int first = kind ? 1 : 0;
            for (int i = first; i < parts.Length; i++)
                if (float.TryParse(parts[i].Trim(), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float v))
                    parts[i] = Fmt(change(i - first, v));
            return string.Join(",", parts);
        }
        OutlineCz *= f;
        OutlineRx *= f;
        OutlineRz *= f;
        HolePos = new Vector2(HolePos.X * f, HolePos.Y * f);
        HoleRadius *= f;
        BarPos = new Vector2(BarPos.X * f, BarPos.Y * f);
        BarRadius *= f;
        BankSummit = new Vector3(BankSummit.X * f, BankSummit.Y, BankSummit.Z * f);
        SecondBankSummit = new Vector3(SecondBankSummit.X * f, SecondBankSummit.Y, SecondBankSummit.Z * f);
        Lobes = Lobes.Select(e => Edit(e, false, (i, v) => i < 4 ? v * f : v)).ToArray();
        Islands = Islands.Select(e => Edit(e, false, (i, v) => i < 3 ? v * f : v)).ToArray();
        // landmarks: "kind,x,z[,yaw,size]"; a bridge's or a dike's fourth number is its length across the water
        Landmarks = Landmarks.Select(e =>
        {
            string k = e.Split(',')[0].Trim();
            return Edit(e, true, (i, v) => i < 2 || (i == 3 && k is "bridge" or "dike") ? v * f : v);
        }).ToArray();
        ReedBanks = ReedBanks.Select(e => Edit(e, false, (i, v) => i < 2 ? v * f : v)).ToArray();
        if (Viewpoint.Length > 0)
            Viewpoint = Edit(Viewpoint, false, (i, v) => i < 2 ? v * f : v);
        var plaza = new Vector2(PlazaCenter.X * f, PlazaCenter.Y * f);
        float dx = plaza.X - PlazaCenter.X, dz = plaza.Y - PlazaCenter.Y;
        PlazaCenter = plaza;
        Buildings = Buildings.Select(e => Edit(e, true, (i, v) => i == 0 ? v + dx : i == 1 ? v + dz : v)).ToArray();
        Streets = Streets.Select(e => Edit(e, false, (i, v) => i % 2 == 0 ? v + dx : v + dz)).ToArray();
    }

    public System.Collections.Generic.List<BuildingSpec> BuildingSpecs()
    {
        var list = new System.Collections.Generic.List<BuildingSpec>();
        foreach (var raw in Buildings)
        {
            var spec = BuildingSpec.Parse(raw);
            if (spec != null)
                list.Add(spec);
        }
        return list;
    }

    public float AbundanceOf(string speciesName) =>
        Abundance.TryGetValue(speciesName, out var v) ? v.AsSingle() : 0f;
}

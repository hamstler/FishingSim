using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using FishingSim.Compat;
using FishingSim.Core;
using FishingSim.Core.Methods;
using FishingSim.Data;
using Newtonsoft.Json;

namespace FishingSim.Game;

/// <summary>A fish kept in the keepnet.</summary>
public sealed class KeptFish
{
    public string Species { get; set; } = "";
    public string Name { get; set; } = "";
    public float Weight { get; set; }
}

/// <summary>
/// The angler's progress: money, experience, owned and equipped tackle, bait, the keepnet and records. Saved as JSON in
/// the game's user folder (FISHSIM_NO_SAVE=1 keeps it in memory).
/// </summary>
public sealed class Profile
{
    public sealed class QuickGear
    {
        public string Rod { get; set; } = "";
        public string Reel { get; set; } = "";
        public string Line { get; set; } = "";
        public string Hook { get; set; } = "";
        public string Bait { get; set; } = "";
        public RigMode Mode { get; set; }
        public string Leader { get; set; } = "";
        public int Part { get; set; } = -1;
    }
    public Dictionary<string,QuickGear> Assemblies { get; set; } = new();
    public RigMode Mode { get; set; }
    public string Leader { get; set; } = "";
    public QuickGear?[] Belt { get; set; } = new QuickGear?[9];

    // Share inventory and wear dictionaries, keep equipped IDs local to each rest.
    internal Profile ForkForRod() => (Profile)MemberwiseClone();
    public const int StartMoney = 60;
    public const int StarterWorms = 10;

    [JsonIgnore] public bool EquipmentTrial { get; private set; }

    public void StartEquipmentTrial()
    {
        EquipmentTrial = true;
        Money = 100000000;
        Xp = Career.XpForLevel(Career.MaxLevel);
    }

    public int Money { get; set; } = StartMoney;
    public int Xp { get; set; }
    public Tournaments.TournamentRecord? LastTournament { get; set; }

    /// <summary>The level curve the XP was earned on: missing (null) = the old 60 (L-1)^2, 2 = Core/Career's (0.15).</summary>
    public int? XpCurve { get; set; }

    /// <summary>One-time competences done (Core/Career ids, "lake_N", "species:Name").</summary>
    public HashSet<string> Competences { get; set; } = new();

    /// <summary>The fish market's glut per "fishery:species": kg sold lately, and when (Clock hours).</summary>
    public Dictionary<string, float> Glut { get; set; } = new();
    public Dictionary<string, float> GlutAt { get; set; } = new();

    /// <summary>Career figures for balancing (docs/PROGRESJA_5000H.md, step 1): time fished, XP, income and spending.</summary>
    public CareerStats Stats { get; set; } = new();

    public sealed class CareerStats
    {
        public double Seconds { get; set; }
        public long Xp { get; set; }
        public long Income { get; set; }
        public long Spent { get; set; }
    }

    public void GainXp(int xp)
    {
        Xp += xp;
        Stats.Xp += xp;
    }

    public void Earn(int money)
    {
        Money += money;
        Stats.Income += money;
    }

    public void Spend(int money)
    {
        if (EquipmentTrial) return;
        Money -= money;
        Stats.Spent += money;
    }

    /// <summary>
    /// An old profile moves to the new level curve keeping its level and its share of the way to the next, and its
    /// retired reels (the Meshy models' items, RetiredGear) become the factory reels that replace them.
    /// </summary>
    public void Upgrade()
    {
        MigrateRetired();
        if (XpCurve == 2)
            return;
        Xp = Career.MigrateXp(Xp);
        XpCurve = 2;
    }

    /// <summary>
    /// Each retired reel owned or in use becomes its factory successor (RetiredGear.Reels, nearest in drag and capacity):
    /// the save keeps a reel of the same class, the retired id leaves the inventory. Runs at every load (idempotent).
    /// The series rods kept their ids (only their model changed), so they need nothing.
    /// </summary>
    public int MigrateRetired()
    {
        int moved = 0;
        foreach (var id in Owned.Where(o => RetiredGear.Reels.ContainsKey(o)).ToList())
        {
            Owned.Remove(id);
            Owned.Add(RetiredGear.Reels[id]);
            moved++;
        }
        if (RetiredGear.Reels.TryGetValue(Reel, out var next))
        {
            Reel = next;
            Owned.Add(next);
            moved++;
        }
        return moved;
    }

    /// <summary>
    /// The competences a landed fish completes (marked done and paid in XP). The journal's own entry for a new species
    /// and the first fish on a fishery count as competences too.
    /// </summary>
    public List<Career.Competence> Complete(in Career.CatchFacts facts)
    {
        var got = Career.Completed(facts, Competences, Level);
        foreach (var c in got)
        {
            Competences.Add(c.Id);
            GainXp(c.Xp);
        }
        return got;
    }

    private string GlutKey(string species) => Location + ":" + species;

    private float GlutOf(string species)
    {
        string key = GlutKey(species);
        if (!Glut.TryGetValue(key, out float kg))
            return 0f;
        return Career.Decay(kg, Clock - GlutAt.GetValueOrDefault(key, Clock));
    }

    /// <summary>The keepnet sold here now: each species at the price its glut at this fishery leaves.</summary>
    private (int Total, Dictionary<string, float> Gluts) Market(bool sell)
    {
        int total = 0;
        var gluts = new Dictionary<string, float>();
        foreach (var group in Keepnet.GroupBy(f => f.Species))
        {
            if (Tackle.Species(group.Key) is not { } sp)
                continue;
            var fish = group.OrderByDescending(f => f.Weight).Select(f => (Progression.FishValue(sp, f.Weight), f.Weight));
            var (sum, glut) = Career.Sell(fish, GlutOf(group.Key), Career.Saturation(sp.MaxWeight));
            total += sum;
            gluts[group.Key] = glut;
        }
        return (total, gluts);
    }

    /// <summary>The price's share the buyer here pays for a species now (1 = full).</summary>
    public float DemandFor(string species) =>
        Tackle.Species(species) is { } sp ? Career.DemandFactor(GlutOf(species), Career.Saturation(sp.MaxWeight)) : 1f;
    public int Location { get; set; }
    public float Hour { get; set; } = 7f;
    public string Rod { get; set; } = "s_jesion_240";
    public string Reel { get; set; } = RetiredGear.StarterReel;
    public string Line { get; set; } = "g_zylka_016_przezroczysta";
    public string Hook { get; set; } = "hak5";
    public string Bait { get; set; } = "worm";
    public HashSet<string> Owned { get; set; } = new() { "s_jesion_240", RetiredGear.StarterReel, "g_zylka_016_przezroczysta", "hak5" };
    public Dictionary<string, int> Baits { get; set; } = new() { ["worm"] = StarterWorms };
    public List<KeptFish> Keepnet { get; set; } = new();
    public Dictionary<string, float> Records { get; set; } = new();
    public int Caught { get; set; }

    /// <summary>Line wear per line id (0 .. 0.6: the share of its strength lost; Core/Methods/LineWear).</summary>
    public Dictionary<string, float> LineWear { get; set; } = new();

    /// <summary>Hook dullness per hook id (0 .. 0.6; Core/Methods/HookWear).</summary>
    public Dictionary<string, float> HookDull { get; set; } = new();

    /// <summary>How far fights have bent each hook (0 new .. 1 worn out; Core/Methods/HookQuality).</summary>
    public Dictionary<string, float> HookBent { get; set; } = new();

    /// <summary>Twist per line id (turns put in by spinning lures; Core/Methods/LineTwist).</summary>
    public Dictionary<string, float> LineTwist { get; set; } = new();

    /// <summary>Fish kept today per species (Core/Methods/BagLimits), and which day that is.</summary>
    public Dictionary<string, int> KeptToday { get; set; } = new();
    public int KeptDay { get; set; } = -1;

    public float WearOf(string line) => LineWear.TryGetValue(line, out var w) ? w : 0f;
    public float DullOf(string hook) => HookDull.TryGetValue(hook, out var d) ? d : 0f;
    public float BentOf(string hook) => HookBent.TryGetValue(hook, out var b) ? b : 0f;

    /// <summary>A new hook of the same kind replaces a blunt or bent one.</summary>
    public void RenewHook(string id)
    {
        HookDull.Remove(id);
        HookBent.Remove(id);
    }
    public float TwistOf(string line) => LineTwist.TryGetValue(line, out var t) ? t : 0f;

    /// <summary>How many of a species were kept today (the day from the profile's clock).</summary>
    public int KeptOf(string species)
    {
        int day = (int)(Clock / 24f);
        if (day != KeptDay)
        {
            KeptToday.Clear();
            KeptDay = day;
        }
        return KeptToday.TryGetValue(species, out var n) ? n : 0;
    }

    /// <summary>Forest pickings (Core/Camp/Foraging ids -> pieces).</summary>
    public Dictionary<string, int> Pantry { get; set; } = new();

    /// <summary>The last meal's buff and until when it lasts (Clock hours).</summary>
    public string MealId { get; set; } = "";
    public float MealUntil { get; set; }

    [JsonIgnore]
    public Core.Camp.MealBuff? ActiveMeal =>
        MealUntil > Clock ? Core.Camp.Cooking.All.FirstOrDefault(r => r.Id == MealId)?.Buff : null;

    public bool HasAccessory(string id) => Owned.Contains(id);

    /// <summary>Notices already handed in ("day:place:index").</summary>
    public HashSet<string> Notices { get; set; } = new();

    /// <summary>Cooks a dish from the keepnet (and the pantry); returns what happened.</summary>
    public string Cook(Core.Camp.Recipe r)
    {
        var fish = Keepnet.Select((f, i) => new Core.Camp.Cooking.Ingredient(i, f.Weight,
            Tackle.Species(f.Species) is { } sp ? Progression.FishValue(sp, f.Weight) : 0,
            Tackle.Species(f.Species) is { } s2 && f.Weight < s2.LegalWeight)).ToList();
        if (Core.Camp.Cooking.Missing(r, fish, HasAccessory("garnek"), Pantry) is { } why)
            return why;
        var take = Core.Camp.Cooking.Pick(r, fish)!.OrderByDescending(i => i).ToList();
        foreach (int i in take)
            Keepnet.RemoveAt(i);
        if (r.Extras != null)
            foreach (var (id, n) in r.Extras)
                Pantry[id] = Pantry.GetValueOrDefault(id) - n;
        MealId = r.Id;
        MealUntil = Clock + r.Buff.Hours;
        return $"{r.Name}: {r.Buff.Name} na {r.Buff.Hours:0} godz. (+{r.Buff.XpBonus * 100f:0}% doświadczenia, szybsze brania).";
    }

    /// <summary>Game hours played in all (the market's and the smokehouse's clock).</summary>
    public float Clock { get; set; }

    /// <summary>Fish hanging in the smokehouse and when they went in (-1 = none).</summary>
    public List<KeptFish> Smoking { get; set; } = new();
    public float SmokingSince { get; set; } = -1f;

    /// <summary>Puts every keepnet fish the smokehouse takes into the smoke; returns the fee paid, or a refusal.</summary>
    public string StartSmoking()
    {
        if (Smoking.Count > 0)
            return "W wędzarni już wisi partia ryb.";
        var take = Keepnet.Where(f => Tackle.Species(f.Species) is { } sp
            && Core.Camp.Smoking.Refusal(f.Weight, f.Weight < sp.LegalWeight, false) == null).ToList();
        if (take.Count == 0)
            return "W siatce nie ma ryb do wędzenia (od 100 g, wymiarowe).";
        int fee = Core.Camp.Smoking.Fee(take.Sum(f => f.Weight));
        if (Money < fee)
            return $"Opłata za drewno: {fee} zł. Za mało pieniędzy.";
        Spend(fee);
        foreach (var f in take)
            Keepnet.Remove(f);
        Smoking.AddRange(take);
        SmokingSince = Clock;
        return $"{take.Count} ryb w wędzarni (opłata {fee} zł). Gotowe za {Core.Camp.Smoking.Hours:0} godz. gry.";
    }

    public float SmokingHoursLeft => Smoking.Count == 0 ? 0f : Core.Camp.Smoking.HoursLeft(SmokingSince, Clock);

    /// <summary>Collects exactly the required number from a ready batch for a village request.</summary>
    internal string? TakeSmoked(int count)
    {
        if (count <= 0)
            throw new ArgumentOutOfRangeException(nameof(count));
        if (Smoking.Count == 0)
            return "Najpierw oddaj ryby do wędzenia.";
        float hoursLeft = SmokingHoursLeft;
        if (hoursLeft > 0f)
            return $"Ryby będą uwędzone za {MathF.Ceiling(hoursLeft * 60f):0} min gry.";
        if (Smoking.Count < count)
            return $"Potrzeba {count} wędzonych ryb. Gotowych: {Smoking.Count}.";

        Smoking.RemoveRange(0, count);
        if (Smoking.Count == 0)
            SmokingSince = -1f;
        return null;
    }

    public int SmokedValue() => Smoking.Sum(f => Tackle.Species(f.Species) is { } sp
        ? Core.Camp.Smoking.SmokedValue(Progression.FishValue(sp, f.Weight), 1f) : 0);

    /// <summary>Sells a ready batch to the smokehouse keeper.</summary>
    public int SellSmoked()
    {
        int total = SmokedValue();
        Earn(total);
        Smoking.Clear();
        SmokingSince = -1f;
        return total;
    }

    [JsonIgnore]
    public int Level
    {
        get
        {
            return Career.LevelOf(Xp);
        }
    }

    public int BaitCount(string id) => Baits.TryGetValue(id, out int n) ? n : 0;

    public void UseBait()
    {
        if (EquipmentTrial) return;
        var bait = Tackle.Bait(Bait);
        if (bait == null || bait.Reusable)
            return;
        int left = BaitCount(Bait) - 1;
        if (left > 0)
            Baits[Bait] = left;
        else
        {
            Baits.Remove(Bait);
            Bait = Baits.Keys.FirstOrDefault() ?? "";
        }
    }

    public void AddCatch(FishSpecies sp, float weight)
    {
        Caught++;
        GainXp((int)(Progression.FishXp(sp, weight) * (1f + (ActiveMeal?.XpBonus ?? 0f))));
        if (!Records.TryGetValue(sp.SpeciesName, out float best) || weight > best)
            Records[sp.SpeciesName] = weight;
    }

    /// <summary>What the buyer here pays for the whole keepnet now (lower for species sold here lately).</summary>
    public int KeepnetValue() => Market(false).Total;

    /// <summary>The keepnet at full price (no glut).</summary>
    public int KeepnetBaseValue() => Keepnet.Sum(f => Tackle.Species(f.Species) is { } sp ? Progression.FishValue(sp, f.Weight) : 0);

    public int SellKeepnet()
    {
        var (total, gluts) = Market(true);
        foreach (var (species, kg) in gluts)
        {
            Glut[GlutKey(species)] = kg;
            GlutAt[GlutKey(species)] = Clock;
        }
        Earn(total);
        Keepnet.Clear();
        return total;
    }

    /// <summary>What the shop pays for a used piece (Core/Career.ResaleValue: 40% less its wear); 0 = not bought back
    /// (bait, the gear in use, the starter kit's free pieces).</summary>
    public int ResaleValue(TackleItem item)
    {
        if (!Owned.Contains(item.ItemId) || item is BaitData || item.Price <= 0)
            return 0;
        if (item.ItemId == Rod || item.ItemId == Reel || item.ItemId == Line || item.ItemId == Leader || item.ItemId == Hook)
            return 0;
        float wear = item is LineData ? WearOf(item.ItemId) : item is HookData ? Math.Max(DullOf(item.ItemId) / 0.6f, BentOf(item.ItemId)) : 0f;
        return Career.ResaleValue(item.Price, wear);
    }

    public int SellGear(TackleItem item)
    {
        int value = ResaleValue(item);
        if (value <= 0)
            return 0;
        Owned.Remove(item.ItemId);
        LineWear.Remove(item.ItemId);
        HookDull.Remove(item.ItemId);
        HookBent.Remove(item.ItemId);
        LineTwist.Remove(item.ItemId);
        Earn(value);
        return value;
    }

    /// <summary>A broken item leaves the inventory; the starter piece of that kind comes back if nothing else is owned.</summary>
    public void Destroy(string id)
    {
        Owned.Remove(id);
        LineWear.Remove(id);
        HookDull.Remove(id);
        HookBent.Remove(id);
        LineTwist.Remove(id);
        if (Rod == id) Rod = Owned.FirstOrDefault(o => Tackle.Rod(o) != null) ?? "";
        if (Line == id) Line = Owned.FirstOrDefault(o => Tackle.Line(o) != null) ?? "";
        if (Hook == id) Hook = Owned.FirstOrDefault(o => Tackle.Hook(o) != null) ?? "";
    }

    /// <summary>When the angler cannot fish and cannot afford to, the shop gives the starter kit back.</summary>
    public bool ClaimFreeKit()
    {
        bool needsHook = Tackle.Rod(Rod)?.Kind != RodKind.Spinning;
        bool missing = Tackle.Rod(Rod) == null || Tackle.Reel(Reel) == null || Tackle.Line(Line) == null
                       || needsHook && Tackle.Hook(Hook) == null || BaitCount(Bait) <= 0;
        if (!missing || Money >= 40)
            return false;
        var kit = new Profile();
        foreach (var id in kit.Owned)
            Owned.Add(id);
        if (Tackle.Rod(Rod) == null) Rod = kit.Rod;
        if (Tackle.Reel(Reel) == null) Reel = kit.Reel;
        if (Tackle.Line(Line) == null) Line = kit.Line;
        if (needsHook && Tackle.Hook(Hook) == null) Hook = kit.Hook;
        if (BaitCount(Bait) <= 0)
        {
            Baits["worm"] = BaitCount("worm") + StarterWorms;
            Bait = "worm";
        }
        return true;
    }

    // ------------------------------------------------------------------ saving
    public static string? SavePath { get; set; }
    internal bool SaveProblem { get; private set; }
    private bool _saveUnreadable;

    public static Profile Load()
    {
        try
        {
            if (SavePath != null && SaveFile.Read<Profile>(SavePath) is { } p)
            {
                p.Upgrade();
                return p;
            }
        }
        catch (Exception e)
        {
            UnityEngine.Debug.LogError($"Profile read failed: {e.Message}");
            return new Profile { XpCurve = 2, _saveUnreadable = true, SaveProblem = true };
        }
        return new Profile { XpCurve = 2 };
    }

    public void Save()
    {
        if (EquipmentTrial || SavePath == null || _saveUnreadable)
            return;
        try
        {
            SaveFile.Write(SavePath, this);
            SaveProblem = false;
        }
        catch (Exception e)
        {
            SaveProblem = true;
            UnityEngine.Debug.LogError($"Profile save failed: {e.Message}");
        }
    }
}

/// <summary>The shop's catalogue and lookups by id (records from StreamingAssets/data).</summary>
public static class Tackle
{
    private static List<RodData>? _rods;
    private static List<ReelData>? _reels;
    private static List<LineData>? _lines;
    private static List<HookData>? _hooks;
    private static List<LeaderData>? _leaders;
    public static IReadOnlyList<LeaderData> Leaders => _leaders ??= All<LeaderData>("leaders", _ => true);
    public static LeaderData? Leader(string id)
    {
        if (string.IsNullOrEmpty(id) || id == "brak") return null;
        foreach (var l in Leaders) if (l.ItemId == id) return l;
        return null;
    }
    private static List<BaitData>? _baits;
    private static List<AccessoryData>? _accessories;
    private static List<FishSpecies>? _species;

    // the reels sold: Project Precision's (fr_, tools/unity/factory_gear.py) and the factory's first reel; the Meshy
    // reels' items are retired (RetiredGear) and stay readable for old saves (Tackle.Reel by id)
    private static readonly string[] ShopReels = { "r_kaminari_raiden_3000" };

    private static List<T> All<T>(string folder, Func<string, bool> keep) where T : class
    {
        var list = new List<T>();
        string dir = Path.Combine(DataStore.Root, "tackle", folder);
        if (!Directory.Exists(dir))
            return list;
        foreach (var file in Directory.GetFiles(dir, "*.json").OrderBy(f => f, StringComparer.Ordinal))
        {
            string id = Path.GetFileNameWithoutExtension(file);
            if (keep(id) && DataStore.Load<T>($"res://data/tackle/{folder}/{id}.tres") is { } item)
                list.Add(item);
        }
        return list;
    }

    public static IReadOnlyList<RodData> Rods => _rods ??= All<RodData>("rods", id => id.StartsWith("s_"))
        .OrderBy(r => r.RequiredLevel).ThenBy(r => r.Price).ToList();
    public static IReadOnlyList<ReelData> Reels => _reels ??= All<ReelData>("reels", id => id.StartsWith("fr_") || ShopReels.Contains(id))
        .OrderBy(r => r.RequiredLevel).ThenBy(r => r.Price).ToList();
    public static IReadOnlyList<LineData> Lines => _lines ??= All<LineData>("lines", id => id.StartsWith("g_"))
        .OrderBy(r => r.RequiredLevel).ThenBy(r => r.Price).ToList();
    public static IReadOnlyList<HookData> Hooks => _hooks ??= All<HookData>("hooks", _ => true)
        .OrderBy(h => h.Size).ToList();
    public static IReadOnlyList<BaitData> Baits => _baits ??= All<BaitData>("baits", _ => true)
        .OrderBy(r => r.RequiredLevel).ThenBy(r => r.Price).ToList();
    public static IReadOnlyList<AccessoryData> Accessories => _accessories ??= All<AccessoryData>("accessories", _ => true)
        .OrderBy(r => r.RequiredLevel).ThenBy(r => r.Price).ToList();
    public static IReadOnlyList<FishSpecies> AllSpecies => _species ??= SpeciesCatalog.Paths
        .Select(p => DataStore.Load<FishSpecies>(p)).Where(s => s != null).Select(s => s!).ToList();

    public static RodData? Rod(string id) => Find(Rods, id) ?? DataStore.Load<RodData>($"res://data/tackle/rods/{id}.tres");
    public static ReelData? Reel(string id) => Find(Reels, id) ?? DataStore.Load<ReelData>($"res://data/tackle/reels/{id}.tres");
    public static LineData? Line(string id) => Find(Lines, id);
    public static HookData? Hook(string id) => Find(Hooks, id);
    public static BaitData? Bait(string id) => Find(Baits, id);
    public static FishSpecies? Species(string name) => AllSpecies.FirstOrDefault(s => s.SpeciesName == name);

    private static T? Find<T>(IEnumerable<T> list, string id) where T : TackleItem =>
        string.IsNullOrEmpty(id) ? null : list.FirstOrDefault(i => i.ItemId == id);
}

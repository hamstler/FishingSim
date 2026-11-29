using System;
using System.Collections.Generic;

namespace FishingSim.Core;

/// <summary>
/// The career of docs/PROGRESJA_5000H.md (Codex's design, 2026-11-29): level 100 after about 5000 hours of play, XP from
/// fish (kept or released alike), one-time competences and the journal, a fish market whose prices fall with what was
/// sold at a fishery and recover with the world's time, and used gear bought back at a predictable price. Pure.
/// </summary>
public static class Career
{
    public const int MaxLevel = 100;

    /// <summary>The curve's anchors (level, total XP): straight lines between them.</summary>
    private static readonly (int Level, int Xp)[] Anchors =
    {
        (1, 0), (8, 1800), (18, 10200), (32, 34200), (48, 88200), (63, 175200), (76, 299200), (89, 491200), (100, 771700),
    };

    /// <summary>Total XP for <paramref name="level"/> (1 = 0, 2 = 257, 18 = 10 200, 100 = 771 700); past 100 unreachable.</summary>
    public static int XpForLevel(int level)
    {
        if (level <= 1)
            return 0;
        if (level > MaxLevel)
            return int.MaxValue;
        for (int i = 1; i < Anchors.Length; i++)
            if (level <= Anchors[i].Level)
            {
                var (l0, x0) = Anchors[i - 1];
                var (l1, x1) = Anchors[i];
                return (int)Math.Round(x0 + (x1 - x0) * (double)(level - l0) / (l1 - l0), MidpointRounding.AwayFromZero);
            }
        return Anchors[^1].Xp;
    }

    public static int LevelOf(int xp)
    {
        int level = 1;
        while (level < MaxLevel && xp >= XpForLevel(level + 1))
            level++;
        return level;
    }

    /// <summary>The curve before 0.15: 60 (level - 1)^2.</summary>
    public static int OldXpForLevel(int level) => level <= 1 ? 0 : 60 * (level - 1) * (level - 1);

    /// <summary>
    /// An old profile's XP on the new curve: the same level and the same share of the way to the next one, so no angler
    /// loses a level, a fishery or a piece of gear by the change.
    /// </summary>
    public static int MigrateXp(int oldXp)
    {
        if (oldXp <= 0)
            return 0;
        int level = 1;
        while (level < MaxLevel && oldXp >= OldXpForLevel(level + 1))
            level++;
        if (level >= MaxLevel)
            return XpForLevel(MaxLevel) + (oldXp - OldXpForLevel(MaxLevel));
        int o0 = OldXpForLevel(level), o1 = OldXpForLevel(level + 1);
        double share = (oldXp - o0) / (double)(o1 - o0);
        int n0 = XpForLevel(level), n1 = XpForLevel(level + 1);
        return Math.Min(n1 - 1, (int)Math.Round(n0 + share * (n1 - n0)));
    }

    // ------------------------------------------------------------------ competences

    /// <summary>A one-time competence: done once per angler, paid in XP.</summary>
    public sealed record Competence(string Id, string Name, string What, int Xp);

    /// <summary>What happened at a landed fish, for the competences.</summary>
    public readonly record struct CatchFacts(
        string Species, float Weight, float MaxWeight, string Method, bool FromBoat, bool Night, float Depth,
        float Cover, float FightSeconds, int Location, string LocationName, int SpeciesKnown, bool NewSpecies);

    public static readonly Competence[] All =
    {
        new("first_fish", "Pierwsza ryba", "Wyholuj swoją pierwszą rybę.", 10),
        new("method_float", "Spławik", "Złów rybę metodą spławikową.", 15),
        new("method_bottom", "Grunt", "Złów rybę na grunt z koszykiem.", 15),
        new("method_spinning", "Spinning", "Złów rybę na przynętę sztuczną.", 15),
        new("boat", "Z łodzi", "Złów rybę z łodzi.", 25),
        new("night", "Nocny połów", "Złów rybę po zmroku.", 25),
        new("deep", "Głęboka woda", "Złów rybę z miejsca głębszego niż 5 m.", 25),
        new("cover", "Przy zawadach", "Złów rybę w roślinności albo przy zatopionym drzewie.", 25),
        new("long_fight", "Cierpliwy hol", "Wyholuj rybę po holu dłuższym niż minuta.", 25),
        new("trophy", "Trofeum", "Złów rybę o masie co najmniej 60% największej spotykanej masy gatunku.", 50),
        new("species_5", "Pięć gatunków", "Złów pięć różnych gatunków.", 30),
        new("species_10", "Dziesięć gatunków", "Złów dziesięć różnych gatunków.", 60),
        new("species_20", "Dwadzieścia gatunków", "Złów dwadzieścia różnych gatunków.", 120),
        new("species_40", "Czterdzieści gatunków", "Złów czterdzieści różnych gatunków.", 300),
    };

    /// <summary>XP for a species entered in the journal for the first time (documentation), at the first stage.</summary>
    public const int NewSpeciesXp = 8;

    /// <summary>XP for the first fish on each fishery (exploration), by its id "lake_&lt;index&gt;", at the first stage.</summary>
    public const int NewFisheryXp = 15;

    /// <summary>The design's XP per hour by stage (up to level, XP/h): docs/PROGRESJA_5000H.md's table.</summary>
    private static readonly (int Upto, int XpPerHour)[] Pace =
        { (8, 90), (18, 105), (32, 120), (48, 135), (63, 145), (76, 155), (89, 160), (100, 165) };

    /// <summary>The design's XP per hour at <paramref name="level"/> (90 at the start .. 165 at the end).</summary>
    public static int PaceAt(int level)
    {
        foreach (var (upto, xp) in Pace)
            if (level < upto)
                return xp;
        return Pace[^1].XpPerHour;
    }

    /// <summary>
    /// A competence's XP at the angler's level: its base (the first stage's) grown with the design's pace, so it stays
    /// the same share of an hour's play (slowed down at the user's request: the first fish no longer lifts a new angler
    /// a level in minutes; level 2 now comes after about two to three hours, as the design plans).
    /// </summary>
    public static int Scaled(int baseXp, int level) =>
        (int)Math.Round(baseXp * PaceAt(level) / 90.0, MidpointRounding.AwayFromZero);

    /// <summary>The competences this catch completes that are not in <paramref name="done"/> yet, their XP scaled to
    /// <paramref name="level"/>.</summary>
    public static List<Competence> Completed(in CatchFacts f, ICollection<string> done, int level = 1)
    {
        var got = new List<Competence>();
        void Check(string id, bool ok)
        {
            if (ok && !done.Contains(id))
                foreach (var c in All)
                    if (c.Id == id)
                        got.Add(c);
        }
        Check("first_fish", true);
        Check("method_float", f.Method == "Float");
        Check("method_bottom", f.Method == "Bottom");
        Check("method_spinning", f.Method == "Spinning");
        Check("boat", f.FromBoat);
        Check("night", f.Night);
        Check("deep", f.Depth > 5f);
        Check("cover", f.Cover > 0.5f);
        Check("long_fight", f.FightSeconds > 60f);
        Check("trophy", f.MaxWeight > 0f && f.Weight >= 0.6f * f.MaxWeight);
        Check("species_5", f.SpeciesKnown >= 5);
        Check("species_10", f.SpeciesKnown >= 10);
        Check("species_20", f.SpeciesKnown >= 20);
        Check("species_40", f.SpeciesKnown >= 40);
        string lake = "lake_" + f.Location;
        if (!done.Contains(lake))
            got.Add(new Competence(lake, "Nowe łowisko: " + f.LocationName, "Pierwsza ryba na tym łowisku.", NewFisheryXp));
        if (f.NewSpecies)
            got.Add(new Competence("species:" + f.Species, "Nowy gatunek: " + f.Species, "Wpis w dzienniku.", NewSpeciesXp));
        for (int i = 0; i < got.Count; i++)
            got[i] = got[i] with { Xp = Scaled(got[i].Xp, level) };
        return got;
    }

    // ------------------------------------------------------------------ the fish market

    /// <summary>Half-life (game hours) of a fishery's glut: the buyer wants fish again after about a day.</summary>
    public const float DemandHalfLife = 24f;

    /// <summary>How much of a species a buyer takes before the price halves: three of its largest fish, at least 5 kg.</summary>
    public static float Saturation(float maxWeight) => Math.Max(5f, 3f * maxWeight);

    /// <summary>The price's share for what was sold lately: 1 with none, 0.5 at saturation, never below 0.35.</summary>
    public static float DemandFactor(float soldKg, float saturationKg) =>
        Math.Max(0.35f, 1f / (1f + Math.Max(0f, soldKg) / Math.Max(saturationKg, 0.1f)));

    /// <summary>The glut left after <paramref name="hours"/> of the world's time.</summary>
    public static float Decay(float soldKg, float hours) =>
        hours <= 0f ? soldKg : soldKg * MathF.Pow(0.5f, hours / DemandHalfLife);

    /// <summary>
    /// Sells fish one by one (heaviest value first is the caller's choice): each at its base price times the demand
    /// left, the glut growing by its weight. Returns the total and the glut after.
    /// </summary>
    public static (int Total, float Glut) Sell(IEnumerable<(int BaseValue, float Weight)> fish, float glut, float saturation)
    {
        int total = 0;
        foreach (var (value, weight) in fish)
        {
            total += (int)MathF.Round(value * DemandFactor(glut, saturation), MidpointRounding.AwayFromZero);
            glut += weight;
        }
        return (total, glut);
    }

    // ------------------------------------------------------------------ used gear

    /// <summary>What the shop pays for used gear: 40% of its price, less its wear (line wear, hook dullness: 0..0.6).</summary>
    public static int ResaleValue(int price, float wear) =>
        Math.Max(0, (int)MathF.Round(price * 0.4f * (1f - Math.Clamp(wear, 0f, 1f)), MidpointRounding.AwayFromZero));
}

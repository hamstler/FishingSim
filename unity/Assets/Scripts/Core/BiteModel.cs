using System;
using System.Collections.Generic;
using System.Linq;
using FishingSim.Data;

namespace FishingSim.Core;

/// <summary>Everything that decides which fish is interested right now.</summary>
/// <param name="BaitId">Id of the equipped bait.</param>
/// <param name="HookSize">Size of the equipped hook (1..10).</param>
/// <param name="Depth">Water depth under the bobber, in metres.</param>
/// <param name="Location">Current location (abundance per species), or null to ignore it.</param>
/// <param name="Period">Time of day, or null to ignore time and weather.</param>
/// <param name="Weather">Current weather (used together with <paramref name="Period"/>).</param>
/// <param name="WaterTemp">The water's temperature in degrees Celsius, or null to ignore it.</param>
/// <param name="Light">Daylight on the water (0 night .. 1 bright midday) for the shallow/deep daily move, or null.</param>
/// <param name="Shoal">The shoal multiplier per species name at the bait (Core/Methods/Shoals), or null for none.</param>
/// <param name="MoonLight">Moonlight on the water at night (0 dark .. 1 clear full moon), or null by day.</param>
/// <param name="BaitLayer">Where the bait is in the water column (1 = on the bottom, 0 = at the surface), or null to ignore it.</param>
public readonly record struct BiteContext(
    string BaitId,
    float HookSize,
    float Depth,
    LocationData? Location = null,
    DayPeriod? Period = null,
    Weather Weather = Weather.Clear,
    float? BaitLayer = null,
    float? WaterTemp = null,
    float? Cover = null,
    float Edge = 0f,
    float? MoonLight = null,
    Func<string, float>? Shoal = null,
    float? Light = null);

/// <summary>One species' share of the bites.</summary>
public readonly record struct BiteChance(FishSpecies Species, float Weight, float Share);

/// <summary>
/// Bite chance = rarity x bait x hook fit x location abundance x depth fit x time of day x weather.
/// All functions are pure, so they are covered by unit tests.
/// </summary>
public static class BiteModel
{
    public const float MinWait = 0.02f;
    public const float MaxWaitDivisor = 2.0f;

    /// <summary>1 for a perfectly sized hook, falling to 0.05 for a hook 6+ sizes off.</summary>
    public static float HookFit(FishSpecies sp, float hookSize) =>
        Math.Clamp(1f - MathF.Abs(hookSize - sp.MouthSize) / 6f, 0.05f, 1f);

    /// <summary>Preferred depth range; each metre outside costs 40%.</summary>
    public static float DepthFit(FishSpecies sp, float depth)
    {
        float outside = MathF.Max(MathF.Max(sp.MinDepth - depth, depth - sp.MaxDepth), 0f);
        return Math.Clamp(1f - outside * 0.4f, 0.03f, 1f);
    }

    public static float TimeMultiplier(FishSpecies sp, DayPeriod period) => period switch
    {
        DayPeriod.Twilight => MathF.Max(sp.DayActivity, sp.NightActivity) * sp.TwilightBonus,
        DayPeriod.Night => sp.NightActivity,
        _ => sp.DayActivity,
    };

    /// <summary>Location abundance x depth x time of day x weather.</summary>
    public static float Habitat(FishSpecies sp, BiteContext ctx)
    {
        float m = 1f;
        if (ctx.Location != null)
            m *= ctx.Location.AbundanceOf(sp.SpeciesName) * DepthFit(sp, ctx.Depth);
        if (ctx.Period is DayPeriod period)
            m *= TimeMultiplier(sp, period) * sp.WeatherMultiplier(ctx.Weather.Key());
        return m;
    }

    public static float Weight(FishSpecies sp, BiteContext ctx) =>
        sp.Rarity * sp.AffinityFor(ctx.BaitId) * HookFit(sp, ctx.HookSize) * Habitat(sp, ctx)
        * (ctx.BaitLayer is float layer ? Methods.FeedingHabits.LayerFit(sp.SpeciesName, layer, ctx.Depth) : 1f)
        * (ctx.WaterTemp is float temp ? Methods.WaterTemperature.Fit(sp.SpeciesName, temp) : 1f)
        * (ctx.Cover is float cover ? Methods.Structure.Fit(sp.SpeciesName, cover, ctx.Edge) : 1f)
        * (ctx.MoonLight is float moon ? Methods.Moon.Fit(sp.SpeciesName, moon) : 1f)
        * (ctx.Shoal?.Invoke(sp.SpeciesName) ?? 1f)
        * (ctx.Light is float light ? Methods.DailyMigration.Fit(ctx.Depth, light, ctx.Cover ?? 0f) : 1f);

    /// <summary>
    /// How well this spot, bait and hour suit the fish of this water (1 = every fish of the lake fully suited); drives
    /// how fast bites come. With a location the sum of weights is measured against the lake's own stock
    /// (rarity x abundance of the species living there), not against every species in the game: a lake with a few
    /// species once came out at 0.001-0.2 everywhere, under the wait's floor, so the spot never mattered.
    /// </summary>
    public static float Attraction(IReadOnlyList<FishSpecies> species, BiteContext ctx)
    {
        float stock = 0f, sum = 0f;
        foreach (var sp in species)
        {
            stock += sp.Rarity * (ctx.Location?.AbundanceOf(sp.SpeciesName) ?? 1f);
            sum += Weight(sp, ctx);
        }
        return stock > 0f ? sum / stock : 1f;
    }

    /// <summary>Seconds until the next bite.</summary>
    public static float WaitSeconds(IRng rng, float minWait, float maxWait, float lineVisibility, float attraction) =>
        rng.Range(minWait, maxWait) * lineVisibility / Math.Clamp(attraction, MinWait, MaxWaitDivisor);

    /// <summary>Share of bites per species, sorted descending. All shares are 0 when nothing wants this bait.</summary>
    public static IReadOnlyList<BiteChance> Chances(IReadOnlyList<FishSpecies> species, BiteContext ctx)
    {
        var weights = species.Select(s => (Species: s, Weight: Weight(s, ctx))).ToList();
        float total = weights.Sum(w => w.Weight);
        return weights
            .Select(w => new BiteChance(w.Species, w.Weight, total > 1e-4f ? w.Weight / total : 0f))
            .OrderByDescending(c => c.Share)
            .ToList();
    }

    /// <summary>Picks the species that bites, or null when nothing here wants this bait/hook.</summary>
    public static FishSpecies? Pick(IReadOnlyList<FishSpecies> species, BiteContext ctx, IRng rng)
    {
        float total = 0f;
        foreach (var sp in species)
            total += Weight(sp, ctx);
        if (total <= 1e-4f)
            return null;

        float roll = rng.NextFloat() * total;
        FishSpecies? chosen = null;
        foreach (var sp in species)
        {
            float w = Weight(sp, ctx);
            if (w <= 0f)
                continue;
            chosen = sp;
            roll -= w;
            if (roll <= 0f)
                break;
        }
        return chosen;
    }

    /// <summary>Skewed towards small fish; bigger hooks flatten the curve so bigger fish show up.</summary>
    public static float RollWeight(FishSpecies sp, float hookSize, IRng rng)
    {
        float exponent = Math.Clamp(2.6f - hookSize * 0.15f, 1f, 2.6f);
        return sp.MinWeight + (sp.MaxWeight - sp.MinWeight) * MathF.Pow(rng.NextFloat(), exponent);
    }
}

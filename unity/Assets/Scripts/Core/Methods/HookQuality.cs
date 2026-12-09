using System;

namespace FishingSim.Core.Methods;

/// <summary>
/// A hook's quality and how fast fights wear it out (pure). Stars (0..5) stand for the steel and its tempering: a better
/// hook is stronger (Strength is already scaled by the stars in the data: tools/tackle/generate_hooks.py) and keeps its
/// shape longer. Every fight bends it a little (more under a heavy load, much more on a cheap hook): the wear lives in
/// Profile.HookBent (0 new .. 1 worn out), a bent hook holds less (it breaks as the weakest link sooner) and sets a
/// little worse, and a worn-out hook goes to the bin after the fish it is in.
/// </summary>
public static class HookQuality
{
    public const int MaxStars = 5;

    /// <summary>Worn out: thrown away after this fish.</summary>
    public const float WornOut = 1f;

    /// <summary>Wear a second at the hook's full strength on a 3-star hook (Rate scales it by the stars).</summary>
    public const float LoadWear = 0.0012f;

    /// <summary>Wear of every fish landed on a 3-star hook (unhooking, the bite of the fish).</summary>
    public const float FishWear = 0.003f;

    /// <summary>The hook's strength (kg) relative to a 3-star hook of the same size and wire (generate_hooks.py).</summary>
    public static float StrengthFactor(int stars) => Stars(stars) switch
    {
        0 => 0.6f, 1 => 0.72f, 2 => 0.85f, 3 => 1f, 4 => 1.12f, _ => 1.25f,
    };

    /// <summary>How fast it wears, relative to a 3-star hook: soft cheap steel bends much sooner.</summary>
    public static float Rate(int stars) => Stars(stars) switch
    {
        0 => 6f, 1 => 3.5f, 2 => 2f, 3 => 1f, 4 => 0.55f, _ => 0.3f,
    };

    /// <summary>The shop's word for how long it lasts.</summary>
    public static string Durability(int stars) => Stars(stars) switch
    {
        0 => "bardzo niska", 1 => "niska", 2 => "przeciętna", 3 => "dobra", 4 => "wysoka", _ => "bardzo wysoka",
    };

    /// <summary>Wear from <paramref name="dt"/> seconds at this tension (kg): grows with the square of the load's share of
    /// the new hook's strength, so a heavy fish on a tight drag wears it far more than many small ones.</summary>
    public static float FromLoad(float tension, float strength, int stars, float dt)
    {
        float share = strength > 0f ? Math.Clamp(tension / strength, 0f, 1.5f) : 0f;
        return LoadWear * Rate(stars) * share * share * MathF.Max(dt, 0f);
    }

    /// <summary>Wear of one landed fish.</summary>
    public static float PerFish(int stars) => FishWear * Rate(stars);

    /// <summary>What a hook with this much wear holds (kg): down to 55 % when worn out.</summary>
    public static float Strength(float strength, float bent) => strength * (1f - 0.45f * Bent(bent));

    /// <summary>How well a bent hook still sets and holds the fish (multiplies the strike chance and the fight's hold).</summary>
    public static float HoldFactor(float bent) => 1f - 0.3f * Bent(bent);

    /// <summary>Bent enough to be worth replacing.</summary>
    public static bool Damaged(float bent) => bent >= 0.15f;

    public static bool Worn(float bent) => bent >= WornOut;

    /// <summary>The HUD's and the shop's word ("" while like new).</summary>
    public static string Word(float bent) =>
        bent >= 0.7f ? "mocno wygięty" : bent >= 0.4f ? "wygięty" : bent >= 0.15f ? "lekko wygięty" : "";

    private static int Stars(int stars) => Math.Clamp(stars, 0, MaxStars);
    private static float Bent(float bent) => Math.Clamp(bent, 0f, WornOut);
}

using System;

namespace FishingSim.Core.Methods;

/// <summary>
/// A hook's quality and what a fight does to it (pure). Stars (0..5) stand for the steel and its tempering: a better hook
/// takes more before it straightens (Strength is already scaled by the stars in the data: tools/tackle/generate_hooks.py)
/// and stays springy nearer to that load (YieldShare). Like real steel it does not creep: a load above the yield opens the
/// gape to a set amount and no further (Target), more load opens it more, and at the full strength it is straight and the
/// fish is gone. The opening is permanent (Profile.HookBent): the wider gape levers the wire harder, so an opened hook
/// opens further at a lower load and holds the fish worse. Cheap over-hardened steel (0-1 star) may snap while it bends.
/// </summary>
public static class HookQuality
{
    public const int MaxStars = 5;

    /// <summary>Fully opened: the hook lets go of the fish and is lost.</summary>
    public const float Straight = 1f;

    /// <summary>How fast the gape follows a sudden load (share of the way to straight a second): a surge is not instant.</summary>
    public const float FollowRate = 2.5f;

    /// <summary>The hook's strength (kg) relative to a 3-star hook of the same size and wire (generate_hooks.py).</summary>
    public static float StrengthFactor(int stars) => Stars(stars) switch
    {
        0 => 0.6f, 1 => 0.72f, 2 => 0.85f, 3 => 1f, 4 => 1.12f, _ => 1.25f,
    };

    /// <summary>The share of its strength at which a new hook starts to open for good (the steel's yield).</summary>
    public static float YieldShare(int stars) => Stars(stars) switch
    {
        0 => 0.55f, 1 => 0.62f, 2 => 0.7f, 3 => 0.78f, 4 => 0.85f, _ => 0.9f,
    };

    /// <summary>The chance of snapping over the whole way from new to straight (0 for tempered hooks).</summary>
    public static float Brittleness(int stars) => Stars(stars) switch
    {
        0 => 0.5f, 1 => 0.2f, _ => 0f,
    };

    /// <summary>How much harder the load levers an opened hook (1 new .. 1.08 straight). Kept small: a stronger feedback
    /// ran away (each bit of opening raised the load enough to open it further) and straightened every hook past its yield.</summary>
    public static float Leverage(float bent) => 1f + 0.08f * Bent(bent);

    /// <summary>How far this load opens the hook (0 .. 1 straight); <paramref name="strength"/> and the stars are the new
    /// hook's.</summary>
    public static float Target(float tension, float strength, int stars, float bent)
    {
        float y = strength * YieldShare(stars), load = tension * Leverage(bent);
        if (load <= y || strength <= y)
            return 0f;
        float over = Math.Clamp((load - y) / (strength - y), 0f, 1f);
        return MathF.Pow(over, 1.5f);
    }

    /// <summary>The opening after <paramref name="dt"/> seconds at this load: it only grows, towards Target.</summary>
    public static float Step(float bent, float tension, float strength, int stars, float dt)
    {
        float target = Target(tension, strength, stars, bent);
        return target <= bent ? bent : MathF.Min(bent + FollowRate * dt, target);
    }

    /// <summary>The chance of snapping while the hook opens from <paramref name="from"/> to <paramref name="to"/>.</summary>
    public static float SnapChance(int stars, float from, float to) =>
        to > from ? Brittleness(stars) * (to - from) : 0f;

    /// <summary>The load (kg) that straightens the hook now.</summary>
    public static float Strength(float strength, float bent) => strength / Leverage(bent);

    /// <summary>The load (kg) above which the hook opens further now.</summary>
    public static float Yield(float strength, int stars, float bent)
    {
        float y = strength * YieldShare(stars);
        return (y + (strength - y) * MathF.Pow(Bent(bent), 1f / 1.5f)) / Leverage(bent);
    }

    /// <summary>How well an opened hook still holds the fish (multiplies the fight's hook hold) and sets on the strike.</summary>
    public static float HoldFactor(float bent) => 1f - 0.6f * Bent(bent);

    /// <summary>Opened enough to be worth replacing.</summary>
    public static bool Damaged(float bent) => bent >= 0.12f;

    /// <summary>The HUD's and the shop's word ("" while straight).</summary>
    public static string Word(float bent) => bent >= 0.6f ? "mocno rozgięty" : bent >= 0.3f ? "rozgięty" : bent >= 0.12f ? "lekko rozgięty" : "";

    private static int Stars(int stars) => Math.Clamp(stars, 0, MaxStars);
    private static float Bent(float bent) => Math.Clamp(bent, 0f, Straight);
}

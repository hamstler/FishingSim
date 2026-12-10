using System;

namespace FishingSim.Core.Methods;

/// <summary>
/// A hook's quality and how loads bend it (pure). Stars (0..5) stand for the steel and its tempering: a better hook is
/// stronger (Strength is already scaled by the stars in the data: tools/tackle/generate_hooks.py) and gives way later.
/// Steel under its yield springs back: a load below YieldShare of the new hook's strength leaves no lasting bend however
/// many fish it lands (what wears such a hook out is its point: HookWear, also faster on cheap hooks). Above the yield the
/// bend is set by the highest load it has met, not by how long it lasts (steel bends at once and a repeat of the same
/// load springs back: Bend's max), plus a little more for every second of a repeated overload (Ratchet: a hook that
/// keeps meeting such loads slowly opens). The bend lives in Profile.HookBent (0 new .. 1 opened). A bent hook still
/// takes the load that bent it (the steel hardens as it bends), so it opens as the weakest link at its full strength
/// as a new one does (a single pull past it bends it all the way: Excess 1), or once repeated overloads have bent it
/// all the way (Worn: the fish comes off); meanwhile its wider gape holds a fish worse (HoldFactor).
/// </summary>
public static class HookQuality
{
    public const int MaxStars = 5;

    /// <summary>Bent all the way open: the fish comes off and the hook is gone.</summary>
    public const float WornOut = 1f;

    /// <summary>The creep of a repeated overload: bend a second at the full strength (less nearer the yield).</summary>
    public const float Ratchet = 0.002f;


    /// <summary>The hook's strength (kg) relative to a 3-star hook of the same size and wire (generate_hooks.py).</summary>
    public static float StrengthFactor(int stars) => Stars(stars) switch
    {
        0 => 0.6f, 1 => 0.72f, 2 => 0.85f, 3 => 1f, 4 => 1.12f, _ => 1.25f,
    };

    /// <summary>The share of its strength a hook takes without a lasting bend (the steel's yield): soft cheap wire
    /// gives way sooner, well tempered steel holds its shape almost to the end.</summary>
    public static float YieldShare(int stars) => Stars(stars) switch
    {
        0 => 0.6f, 1 => 0.68f, 2 => 0.75f, 3 => 0.8f, 4 => 0.86f, _ => 0.9f,
    };

    /// <summary>The load (kg) above which this hook starts to bend.</summary>
    public static float YieldLoad(float strength, int stars) => strength * YieldShare(stars);

    /// <summary>The shop's word for how long it lasts.</summary>
    public static string Durability(int stars) => Stars(stars) switch
    {
        0 => "bardzo niska", 1 => "niska", 2 => "przeciętna", 3 => "dobra", 4 => "wysoka", _ => "bardzo wysoka",
    };

    /// <summary>How far past its yield this tension (kg) takes a new hook of <paramref name="strength"/> kg: 0 at the
    /// yield and below, 1 at the full strength.</summary>
    public static float Excess(float tension, float strength, int stars)
    {
        if (strength <= 0f)
            return 0f;
        float yield = YieldShare(stars);
        return Math.Clamp((tension / strength - yield) / (1f - yield), 0f, 1f);
    }

    /// <summary>The hook's bend after <paramref name="dt"/> seconds at this tension (kg): at least the square of the
    /// excess over the yield (Excess of the new hook's <paramref name="strength"/>), plus the creep of the overload.</summary>
    public static float Bend(float bent, float tension, float strength, int stars, float dt)
    {
        float e = Excess(tension, strength, stars);
        if (e <= 0f)
            return bent;
        return MathF.Min(MathF.Max(bent, e * e) + Ratchet * e * MathF.Max(dt, 0f), WornOut);
    }

    /// <summary>What a hook with this much bend holds (kg): its full strength until it opens (see the class: a lower
    /// value here opened a hook in the very pull that bent it, below its strength).</summary>
    public static float Strength(float strength, float bent) => Bent(bent) >= WornOut ? 0f : strength;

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

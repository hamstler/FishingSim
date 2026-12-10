using System;

namespace FishingSim.Core.Methods;

/// <summary>
/// A hook's point wears (pure): every fish's bony mouth and every snag on stones and wood blunts it a little, and a blunt
/// hook slides over the lip on the strike instead of going in. This, not the bend, is what wears out a hook that never
/// meets a load near its strength (HookQuality), and soft cheap steel blunts sooner (Rate by the stars). A hone puts the point back (H, with the "Osełka" owned);
/// a new hook of the same kind from the shop does too.
/// </summary>
public static class HookWear
{
    /// <summary>The bluntest a hook gets.</summary>
    public const float Max = 0.6f;

    /// <summary>The blunting from snags (each time the hook catches on the bottom).</summary>
    public const float PerSnag = 0.1f;

    /// <summary>The blunting from landing a fish of this weight (bigger, bonier mouths blunt more), on a hook of these
    /// stars.</summary>
    public static float PerFish(float weightKg, int stars = 3) => (0.025f + 0.01f * Math.Clamp(weightKg, 0f, 5f)) * Rate(stars);

    /// <summary>The blunting from one snag on a hook of these stars.</summary>
    public static float Snag(int stars) => PerSnag * Rate(stars);

    /// <summary>How fast the point blunts relative to a 3-star hook: a 0-star point twice as fast, a chemically
    /// sharpened 5-star one at two thirds.</summary>
    public static float Rate(int stars) => Math.Clamp(stars, 0, 5) switch
    {
        0 => 2f, 1 => 1.6f, 2 => 1.3f, 3 => 1f, 4 => 0.8f, _ => 0.65f,
    };

    /// <summary>The strike's chance and the hook's hold multiplier for a hook this blunt (1 sharp .. 0.64 at the worst).</summary>
    public static float SetFactor(float dullness) => 1f - 0.6f * Math.Clamp(dullness, 0f, Max);

    /// <summary>Blunt enough to be worth sharpening or replacing.</summary>
    public static bool Blunt(float dullness) => dullness >= 0.15f;

    /// <summary>The HUD's word ("" while sharp).</summary>
    public static string Word(float dullness) => dullness >= 0.35f ? "tępy" : dullness >= 0.15f ? "stępiony" : "";
}

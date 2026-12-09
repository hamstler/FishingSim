using FishingSim.Compat;

namespace FishingSim.Data;

[GlobalClass]
public partial class HookData : TackleItem
{
    /// <summary>The game's internal scale for the bite model (0.5 for #24 .. 10 for 4/0): bigger = bigger hook.</summary>
    [Export] public float Size { get; set; } = 5f;

    /// <summary>The real size: n &gt; 0 is #n (a bigger number is a smaller hook, #24 the smallest), n &lt; 0 is |n|/0
    /// (4/0 the largest). Written by tools/tackle/generate_hooks.py.</summary>
    [Export] public int RealSize { get; set; } = 10;

    /// <summary>Load (kg) the hook takes before it opens: part of the tackle's weakest link.</summary>
    [Export] public float Strength { get; set; } = 4f;

    /// <summary>Weight of the hook (grams).</summary>
    [Export] public float WeightG { get; set; } = 0.1f;

    /// <summary>Quality 0..5 stars: the steel and its tempering (Core/Methods/HookQuality: strength, when it starts to
    /// open in a fight, whether it may snap). Strength is already scaled by it.</summary>
    [Export] public int Stars { get; set; } = 3;

    /// <summary>The series the shop groups sizes under (one card per series, sizes as chips); empty = its own card.</summary>
    [Export] public string Series { get; set; } = "";

    /// <summary>The bend's shape (sode, chinu, iseama, round, sproat, crystal, limerick, aberdeen, kirbed, octopus,
    /// circle, wide_gape, curved_shank, worm_offset, baitholder, livebait): the factory's pattern for its model.</summary>
    [Export] public string Pattern { get; set; } = "chinu";

    /// <summary>ring or spade.</summary>
    [Export] public string Eye { get; set; } = "ring";

    /// <summary>nickel, black_nickel, bronze, gold, red, blue, ptfe, tin, green, camo.</summary>
    [Export] public string Finish { get; set; } = "black_nickel";

    /// <summary>Wire diameter (mm).</summary>
    [Export] public float WireMm { get; set; }

    /// <summary>"#12" or "2/0".</summary>
    public string Label => RealSize > 0 ? $"#{RealSize}" : $"{-RealSize}/0";
}

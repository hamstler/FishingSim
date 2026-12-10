#!/usr/bin/env python3
"""Writes data/tackle/hooks/*.tres: hook series in real sizes from #24 (smallest) to 4/0 (largest), 0-5 stars.

RealSize > 0 is #n (bigger number = smaller hook), RealSize < 0 is n/0. Size is the game's internal 0.5..10 scale used
by the bite model (hook vs mouth). Run from the repository root, then tools/unity/tres_to_json.py for Unity.

Every size has a base strength (kg the hook takes before it opens, for a 3-star hook of medium wire), a base wire and a
base price that grow smoothly with the size. A series picks its shape (Pattern: the equipment factory's hook pattern),
eye, colour (Finish), wire (fine 0.85 / medium 1 / heavy 1.2 of the base wire), quality (Stars) and sizes:
- strength = base x wire^2.5 (between pulling, d^2, and bending, d^3) x HookQuality.StrengthFactor(stars)
  (Core/Methods/HookQuality.cs: 0.6 .. 1.25); the stars also set the share of it the hook takes without a lasting
  bend (STAR_YIELD = HookQuality.YieldShare: 0.6 .. 0.9) and how fast its point blunts (HookWear.Rate);
- weight = the steel of the wire itself: wire, the length FloatRig.Dress draws the hook at, and per pattern the wire's
  run (eye, shank, bend, point) as a multiple of the hook's length, measured on the B-rep hooks of
  tools/equipment_factory/cad/bait_hook.py (sode 1.54, chinu and iseama 1.75, livebait 1.77; the other patterns
  estimated from their shape). Checked against makers' tables: Browning Sphere Feeder Ultra Lite #16 0.0066 g, #12
  0.012 g; Varivas 2600ST-V (heavier wire) agrees with the same steel volume;
- price = base x STAR_PRICE x (1.15 for heavy wire); level = by size, +2 for 4 stars, +4 for 5.

The first series (kaminari_sode/chinu/iseama, ironwood_offset) keep the old ids hak_*/hakN (saves, the starter kit
hak5) and their old strengths and prices. Brands are invented (never close to a real maker's name)."""
import math, os

#        real, internal size
SIZES = [(24, 0.5), (22, 0.7), (20, 1.0), (18, 1.5), (16, 2.0), (14, 3.0), (12, 4.0), (10, 5.0), (8, 6.0), (6, 7.0),
         (4, 8.0), (2, 8.6), (1, 9.0), (-1, 9.4), (-2, 9.7), (-3, 9.85), (-4, 10.0)]
REALS = [r for r, _ in SIZES]
OLD_IDS = {24: "hak_24", 22: "hak_22", 20: "hak1", 18: "hak_18", 16: "hak2", 14: "hak3", 12: "hak_12", 10: "hak5",
           8: "hak6", 6: "hak_6", 4: "hak8", 2: "hak_2", 1: "hak_1", -1: "hak_1_0", -2: "hak_2_0", -3: "hak_3_0", -4: "hak10"}

STAR_STRENGTH = [0.6, 0.72, 0.85, 1.0, 1.12, 1.25]       # = HookQuality.StrengthFactor
STAR_YIELD = [0.6, 0.68, 0.75, 0.8, 0.86, 0.9]          # = HookQuality.YieldShare
STAR_DURABILITY = ["bardzo niska", "niska", "przeciętna", "dobra", "wysoka", "bardzo wysoka"]  # = HookQuality.Durability
STAR_PRICE = [0.35, 0.55, 0.8, 1.0, 1.6, 2.4]
STAR_LEVEL = [0, 0, 0, 0, 2, 4]
WIRE = {"fine": 0.85, "medium": 1.0, "heavy": 1.2}
WIRE_WORD = {"fine": "cienki drut", "medium": "średni drut", "heavy": "gruby drut"}
# wire length / hook length per pattern (the B-rep hooks for the first four; the rest by shape)
WIRE_RUN = {"sode": 1.54, "chinu": 1.75, "iseama": 1.75, "livebait": 1.77, "baitholder": 1.65, "round": 1.7,
            "sproat": 1.7, "crystal": 1.65, "limerick": 1.7, "aberdeen": 1.75, "kirbed": 1.72, "octopus": 1.6,
            "circle": 1.9, "wide_gape": 1.8, "curved_shank": 1.75, "worm_offset": 1.9}
STEEL = 7.85e-3                                            # g / mm^3

# id, brand, model, pattern, eye, finish, wire, stars, (largest number .. smallest), use
SERIES = [
    # the old hooks (3 stars): ids kept
    ("kaminari_sode", "Kaminari", "Sode", "sode", "spade", "red", "medium", 3, (24, 16),
     "cienki drut na ochotkę, białe robaki i drobnicę"),
    ("kaminari_chinu", "Kaminari", "Chinu", "chinu", "ring", "black_nickel", "medium", 3, (14, 8),
     "uniwersalny na płoć, leszcza, karasia i lina"),
    ("kaminari_iseama", "Kaminari", "Iseama", "iseama", "ring", "black_nickel", "medium", 3, (6, 1),
     "mocny na karpia, lina i większe ryby z dna"),
    ("ironwood_offset", "Ironwood", "Offset", "livebait", "ring", "black_nickel", "medium", 3, (-1, -4),
     "kuty hak na żywca, szczupaka i suma"),
    # 0 stars: market stall hooks
    ("targ_okragly", "Targowy", "Okrągły", "round", "ring", "nickel", "medium", 0, (16, 2),
     "tani hak z miękkiej stali, rozgina się przy większej rybie"),
    ("targ_dlugi", "Targowy", "Długi", "aberdeen", "ring", "bronze", "fine", 0, (14, -1),
     "tani długi trzonek na robaka i żywca, kruchy"),
    # 1 star
    ("wierzba_sode", "Wierzba", "Sode", "sode", "spade", "red", "fine", 1, (22, 10),
     "łopatka na czerwiu i ochotkę, prosta stal"),
    ("wierzba_chinu", "Wierzba", "Chinu", "chinu", "ring", "black_nickel", "medium", 1, (18, 4),
     "uniwersalny i tani, na spławik i grunt"),
    ("wierzba_robak", "Wierzba", "Robakowy", "baitholder", "ring", "bronze", "medium", 1, (10, -1),
     "zadziory na trzonku trzymają robaka"),
    # 2 stars
    ("ostoja_krysztal", "Ostoja", "Kryształ", "crystal", "spade", "tin", "fine", 2, (20, 8),
     "kanciaste kolano, lekki na drobne przynęty"),
    ("ostoja_sproat", "Ostoja", "Sproat", "sproat", "ring", "bronze", "medium", 2, (16, 2),
     "klasyczny łuk, ostrze równoległe do trzonka"),
    ("ostoja_limerick", "Ostoja", "Limerick", "limerick", "ring", "black_nickel", "medium", 2, (12, -1),
     "ostry łuk za ostrzem, na grunt i ryby drapieżne"),
    ("ostoja_kirb", "Ostoja", "Kirb", "kirbed", "ring", "gold", "medium", 2, (14, 2),
     "ostrze odgięte w bok, łatwiej zacina"),
    # 3 stars
    ("kaminari_match", "Kaminari", "Match", "sode", "spade", "red", "fine", 3, (24, 12),
     "cienki drut na wyczynowy spławik"),
    ("kaminari_feeder", "Kaminari", "Feeder", "wide_gape", "ring", "green", "medium", 3, (18, 8),
     "szeroki łuk na koszyk i method feeder"),
    ("borealis_aberdeen", "Borealis", "Aberdeen", "aberdeen", "ring", "bronze", "fine", 3, (12, -2),
     "długi trzonek z cienkiego drutu, żywiec przeżywa"),
    ("borealis_octopus", "Borealis", "Octopus", "octopus", "ring", "black_nickel", "medium", 3, (10, -3),
     "krótki trzonek, odgięte oczko, na żywca i drapieżnika"),
    # 4 stars
    ("hokuto_curve", "Hokuto", "Curve", "curved_shank", "ring", "camo", "heavy", 4, (10, 2),
     "wygięty trzonek, karpiowy przypon włosowy"),
    ("hokuto_wide", "Hokuto", "Wide Gape", "wide_gape", "ring", "ptfe", "medium", 4, (12, 2),
     "szeroki łuk z teflonem, na karpia i lina"),
    ("hokuto_iseama", "Hokuto", "Iseama Pro", "iseama", "ring", "black_nickel", "heavy", 4, (12, 1),
     "kuty, mocny na duże karpie i amury"),
    ("ironwood_circle", "Ironwood", "Circle", "circle", "ring", "black_nickel", "heavy", 4, (4, -4),
     "ostrze zagięte do trzonka, zacina się samo w kąciku pyska; sum"),
    ("ironwood_worm", "Ironwood", "Worm Offset", "worm_offset", "ring", "blue", "medium", 4, (2, -4),
     "załamany trzonek pod gumę na offset"),
    # 5 stars
    ("fjordline_sode", "Fjordline", "Sode Pro", "sode", "spade", "red", "fine", 5, (24, 10),
     "chemicznie ostrzony, cienki i twardy"),
    ("fjordline_chinu", "Fjordline", "Chinu Pro", "chinu", "ring", "black_nickel", "medium", 5, (16, 4),
     "kuty, chemicznie ostrzony, na każdą rybę spokojnego żeru"),
    ("fjordline_curve", "Fjordline", "Curve Pro", "curved_shank", "ring", "ptfe", "heavy", 5, (8, 1),
     "kuty karpiowy z teflonem"),
    ("fjordline_live", "Fjordline", "Live Pro", "livebait", "ring", "nickel", "medium", 5, (8, -3),
     "na żywca przez wargę lub grzbiet, prosty długi grot"),
]
PATTERN_WORD = {"sode": "sode", "chinu": "chinu", "iseama": "iseama", "livebait": "na żywca", "baitholder": "robakowy",
                "round": "okrągły", "sproat": "sproat", "crystal": "kryształ", "limerick": "limerick",
                "aberdeen": "aberdeen", "kirbed": "kirbed", "octopus": "octopus", "circle": "circle",
                "wide_gape": "szeroki łuk", "curved_shank": "wygięty trzonek", "worm_offset": "offset"}
FINISH_WORD = {"nickel": "niklowany", "black_nickel": "czarny nikiel", "bronze": "brązowy", "gold": "złoty",
               "red": "czerwony", "blue": "niebieski", "ptfe": "teflon", "tin": "cynowany", "green": "zielony",
               "camo": "kamuflaż"}


def label(real): return f"#{real}" if real > 0 else f"{-real}/0"
def token(real): return str(real) if real > 0 else f"{-real}_0"
def grams(g): return f"{g:.3f}" if g < 0.1 else f"{g:.2f}"


def length_mm(real):
    """The hook's length as FloatRig.Dress draws it (eye to the bottom of the bend)."""
    return min(max(31.0 * 0.925 ** real, 4.0), 30.0) if real > 0 else 30.0 + 4.0 * -real


def base(real):
    i = REALS.index(real)
    t = i / (len(REALS) - 1)
    strength = 0.8 * (31.25 ** t)                 # 0.8 kg (#24) .. 25 kg (4/0), 3 stars, medium wire
    wire = 0.16 + 0.84 * t ** 1.3                 # mm
    price = 3 + 22 * t ** 1.6
    level = 1 if i <= 9 else 2 if i <= 12 else 3 if i <= 14 else 4
    return strength, wire, price, level


def items():
    out = []
    for sid, brand, model, pattern, eye, finish, wire_kind, stars, (big_n, small_n), use in SERIES:
        a, b = REALS.index(big_n), REALS.index(small_n)
        old = sid in ("kaminari_sode", "kaminari_chinu", "kaminari_iseama", "ironwood_offset")
        for real in REALS[a:b + 1]:
            s0, w0, p0, l0 = base(real)
            k = WIRE[wire_kind]
            wire = w0 * k
            strength = s0 * k ** 2.5 * STAR_STRENGTH[stars]
            weight = STEEL * math.pi * wire * wire / 4 * WIRE_RUN[pattern] * length_mm(real)
            price = max(1, int(round(p0 * STAR_PRICE[stars] * (1.15 if wire_kind == "heavy" else 1.0))))
            level = min(l0 + STAR_LEVEL[stars], 8)
            hid = OLD_IDS[real] if old else f"h_{sid}_{token(real)}"
            out.append(dict(id=hid, series=sid, name=f"{brand} {model} {label(real)} · haczyk",
                            size=dict(SIZES)[real], real=real, strength=strength,
                            weight=weight, price=price, level=level, stars=stars, pattern=pattern, eye=eye,
                            finish=finish, wire=wire, wire_kind=wire_kind, use=use))
    return out


def main():
    os.makedirs("data/tackle/hooks", exist_ok=True)
    made = items()
    for it in made:
        desc = (f"Rozmiar {label(it['real'])}, {PATTERN_WORD[it['pattern']]}, {FINISH_WORD[it['finish']]}, "
                f"{WIRE_WORD[it['wire_kind']]} {it['wire']:.2f} mm, jakość {it['stars']}/5. Wytrzymałość "
                f"{it['strength']:.1f} kg, rozgina się od {it['strength'] * STAR_YIELD[it['stars']]:.1f} kg, "
                f"trwałość {STAR_DURABILITY[it['stars']]}, {grams(it['weight'])} g. "
                f"{it['use'][0].upper() + it['use'][1:]}.")
        body = f"""[gd_resource type="Resource" script_class="HookData" load_steps=2 format=3]

[ext_resource type="Script" path="res://src/Data/HookData.cs" id="1"]

[resource]
script = ExtResource("1")
DisplayName = "{it['name']}"
Size = {it['size']}
RealSize = {it['real']}
Strength = {it['strength']:.2f}
WeightG = {it['weight']:.4f}
Price = {it['price']}
RequiredLevel = {it['level']}
Stars = {it['stars']}
Series = "{it['series']}"
Pattern = "{it['pattern']}"
Eye = "{it['eye']}"
Finish = "{it['finish']}"
WireMm = {it['wire']:.3f}
Description = "{desc}"
"""
        with open(f"data/tackle/hooks/{it['id']}.tres", "w", encoding="utf-8") as f:
            f.write(body)
    ids = {it["id"] for it in made}
    for f in os.listdir("data/tackle/hooks"):
        if f.endswith(".tres") and f[:-5] not in ids:
            print("stale (not written by this generator):", f)
    print(f"{len(made)} hooks in {len(SERIES)} series")


if __name__ == "__main__":
    main()

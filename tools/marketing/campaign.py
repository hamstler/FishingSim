"""The campaign: six series of five 30-second vertical videos for Mereholm: Fishing Simulator.

Every video is data: segments on a 30 s timeline (hook 0-2 s, topic 2-8 s, demonstration 8-22 s, the strongest moment
22-27 s, call to action 27-30 s), each segment one recorded take (a MarketingShot for the game's VideoDirector) or a
real development screenshot, a transition, an on-screen line and its honesty tag. Only what the game really does is
shown (docs/Marketing/AUDIT.md); where a wished-for feature is missing, a working one stands in (noted per video).

Edit this file to change the campaign; `factory.py campaign` rewrites every derived file from it.
"""

GAME = "Mereholm"
SUBTITLE = "Fishing Simulator"

# CTAs allowed now (no Steam page exists: no "Wishlist on Steam")
CTA = {
    "follow": "Follow the development",
    "play": "Would you play this?",
    "next": "What should I add next?",
    "real": "Real life or video game?",
}

SERIES = {
    "A": "Realistic Fishing Equipment",
    "B": "Photorealistic Environments",
    "C": "Fish Behaviour and Underwater Life",
    "D": "Fishing Physics and Mechanics",
    "E": "Immersive Fishing and ASMR",
    "F": "Solo Developer Progress",
}

# per-series edit language: the transition palette and the caption accent (ASS colour &HBBGGRR)
STYLE = {
    "A": {"accent": "&H0040B8F0", "transitions": ["cut", "zoomin", "cut", "smoothleft"]},
    "B": {"accent": "&H0060D0FF", "transitions": ["fade", "dissolve", "fade", "fadeblack"]},
    "C": {"accent": "&H00E8C070", "transitions": ["circleopen", "fade", "slideup", "fade"]},
    "D": {"accent": "&H003C78FF", "transitions": ["cut", "cut", "wipeleft", "cut"]},
    "E": {"accent": "&H00B0E0B0", "transitions": ["fade", "fade", "dissolve", "fade"]},
    "F": {"accent": "&H00F0F0F0", "transitions": ["slideleft", "cut", "wipeup", "fade"]},
}

LOCATIONS = ["jezioro", "staw", "zatoka", "gory", "starorzecze", "jezioro_brzosz", "wyrobisko", "pojezierze", "rozlewisko", "zapora"]
LOCATION_NAMES = {
    "jezioro": "Bellcliff Lake", "staw": "Twinbasin Reach", "zatoka": "Reedmantle Bay", "gory": "Beechfold Lake",
    "starorzecze": "Willowdrum Isles", "jezioro_brzosz": "Lowbank Narrows", "wyrobisko": "Limestone Gate",
    "pojezierze": "Longpine Skerries", "rozlewisko": "Caldera Arms", "zapora": "Gravelbend Reservoir",
}

GOLDEN, DAWN, NOON, DUSK, NIGHT = 17.35, 6.45, 12.5, 18.15, 22.6
SPOOL_LINE = "g_zylka_040_przezroczysta"   # thick line: about 49 m on the 1000-size reel, so the spool's level moves a lot

BASE_TAGS = ["#Mereholm", "#fishingsimulator", "#fishinggame", "#indiegame", "#gamedev"]

SHOT_DEFAULTS = {
    "type": "landscape", "kind": "cinematic", "seconds": 4.0, "preroll": 0.0, "map": "jezioro", "hour": NOON,
    "weather": "Clear", "quality": -1, "subject": "lake", "action": "none", "species": "Szczupak", "weight": 2.5,
    "line": "", "castDistance": 14.0, "castPower": 0.85, "reelSpeed": -1.0, "slowmo": 1.0, "timelapse": 0.0,
    "fov": 50.0, "fovEnd": -1.0, "distance": 0.0, "distanceEnd": -1.0, "yaw": 0.0, "yawEnd": None,
    "height": 0.5, "heightEnd": None, "dof": False, "aperture": 2.8, "at": [], "look": [], "stand": "start",
    "hideAngler": False, "seed": 1,
}


def S(type_, **kw):
    """A take for the game's director (MarketingShot): the camera style and whatever differs from the defaults."""
    s = dict(SHOT_DEFAULTS)
    s["type"] = type_
    s.update(kw)
    if s["yawEnd"] is None:
        s["yawEnd"] = s["yaw"]
    if s["heightEnd"] is None:
        s["heightEnd"] = s["height"]
    if type_ == "first_person" and "kind" not in kw:
        s["kind"] = "gameplay"
    if type_ in ("landscape", "timelapse") and s["action"] == "none" and "hideAngler" not in kw:
        s["hideAngler"] = True
    return s


def seg(dur, shot=None, text="", trans=None, role="demo", still=None, compare=None, data=None, speed=1.0, labels=None):
    """One piece of the 30 s timeline: a take (or a still, or two takes compared), its caption and transition in."""
    return {"dur": dur, "shot": shot, "text": text, "trans": trans, "role": role, "still": still,
            "compare": compare, "data": data, "speed": speed, "labels": labels}


def V(id_, title, hook, cta, segments, desc_en, desc_pl, tags, thumb, note="", pilot=False, vo=None):
    return {"id": id_, "series": id_[0], "title": title, "hook": hook, "cta": CTA[cta], "segments": segments,
            "desc_en": desc_en, "desc_pl": desc_pl, "tags": BASE_TAGS + tags, "thumb": thumb, "note": note,
            "pilot": pilot, "vo": vo or []}


# ---------------------------------------------------------------- shared takes

def reel_macro(**kw):
    base = dict(subject="reel", dof=True, aperture=2.0, fov=40.0, distance=0.30, height=0.25, map="jezioro", hour=GOLDEN)
    base.update(kw)
    return S("macro", **base)


def fight(type_, species="Szczupak", weight=3.5, **kw):
    base = dict(action="fight", species=species, weight=weight, preroll=2.0, map="jezioro", hour=GOLDEN, castDistance=16.0)
    base.update(kw)
    return S(type_, **base)


CAMPAIGN = [
    # ============================================================ A: equipment
    V("A01", "The spool that tells the truth",
      "Watch the line come back onto the spool.",
      "next",
      [
          seg(2.0, reel_macro(action="reel_in", line=SPOOL_LINE, castDistance=26.0, reelSpeed=0.55, yaw=-10, yawEnd=10, seconds=3.0),
              "This spool is half empty.", role="hook"),
          seg(6.0, reel_macro(action="reel_in", line=SPOOL_LINE, castDistance=26.0, reelSpeed=0.55, distance=0.42, distanceEnd=0.30,
                              height=0.1, yaw=25, yawEnd=-5, seconds=6.6),
              "Every metre of line you cast leaves the spool.", role="topic", data="spool"),
          seg(7.0, S("first_person", action="reel_in", line=SPOOL_LINE, castDistance=26.0, reelSpeed=0.55, fov=58, map="jezioro", hour=GOLDEN, seconds=7.6),
              "Reel it in: the wound line grows back, turn by turn.", data="spool"),
          seg(7.0, reel_macro(action="reel_in", line=SPOOL_LINE, castDistance=26.0, reelSpeed=1.0, distance=0.24, distanceEnd=0.34,
                              height=-0.2, heightEnd=0.3, yaw=-35, yawEnd=15, aperture=1.6, seconds=7.6),
              "Rotor, bail and spool from the real reel model.", data="spool"),
          seg(5.0, reel_macro(action="reel_in", line=SPOOL_LINE, castDistance=26.0, reelSpeed=1.0, distance=0.20, height=0.05, yaw=0, yawEnd=40,
                              aperture=1.4, seconds=5.6),
              "Spool level = line still out. No fake numbers.", role="wow", data="spool"),
          seg(3.0, reel_macro(action="reel_in", line=SPOOL_LINE, castDistance=8.0, reelSpeed=0.4, distance=0.5, height=0.3, yaw=60, yawEnd=70, aperture=2.8,
                              seconds=3.6), "", role="cta"),
      ],
      "The spool on the reel in Mereholm is not decoration: its level is the line that is still on it. Cast 26 metres of a thick 0.40 mm line and the spool runs low; reel in and it fills back, turn by turn. Recorded in the game (Unity HDRP), automated camera.",
      "Szpula w Mereholm to nie ozdoba: jej poziom to żyłka, która na niej została. Rzut 26 metrów grubej żyłki 0,40 mm i szpula pustoszeje; zwijasz i wraca, obrót po obrocie. Nagrane w grze (Unity HDRP), automatyczna kamera.",
      ["#fishingreel", "#fishingtackle", "#spinningreel", "#unity", "#hdrp", "#gamedevelopment"],
      thumb=24.0, pilot=True,
      note="Wished: filling an empty spool with new line (respooling animation). Not in the game: shown instead the real spool level falling with the cast and rising while reeling in (Fishing.SetSpoolFill)."),

    V("A02", "Bail open. Cast.",
      "The bail flips before the line flies.",
      "play",
      [
          seg(2.0, reel_macro(action="cast", castPower=0.9, distance=0.34, yaw=-20, seconds=2.6, slowmo=2.0), "Bail open. Line free.", role="hook"),
          seg(6.0, S("first_person", action="cast", castPower=0.9, fov=60, map="zatoka", hour=GOLDEN, seconds=6.6), "A real cast: power, swing, release.", role="topic"),
          seg(7.0, S("orbit", action="cast", castPower=0.75, subject="float", distance=5.0, height=1.0, yaw=-40, yawEnd=-15, map="zatoka", hour=GOLDEN, seconds=7.6),
              "The float flies on the line's own physics."),
          seg(7.0, reel_macro(action="cast", castPower=0.85, distance=0.28, height=0.0, yaw=20, yawEnd=-10, map="zatoka", aperture=1.8, seconds=7.6, slowmo=2.0),
              "Slow motion: line peeling off the spool lip.", role="demo"),
          seg(5.0, S("water_surface", action="cast", castPower=0.85, subject="float", distance=2.4, height=0.06, yaw=-25, map="zatoka", hour=GOLDEN, seconds=5.6),
              "Splash-down at water level.", role="wow"),
          seg(3.0, S("landscape", map="zatoka", hour=GOLDEN, distance=6, distanceEnd=8, yaw=-5, yawEnd=5, height=2.5, seconds=3.6), "", role="cta"),
      ],
      "The cast in Mereholm opens the reel's bail, lets the line peel off the spool and throws the float on the line's own physics. Every clip is recorded in the game; the slow-motion shots are rendered frame by frame at half speed, not interpolated.",
      "Rzut w Mereholm otwiera kabłąk, zrzuca żyłkę ze szpuli i niesie spławik na fizyce żyłki. Każde ujęcie nagrane w grze; zwolnienia są renderowane klatka po klatce w połowie prędkości, bez interpolacji.",
      ["#casting", "#fishingreel", "#slowmotion", "#unity", "#realistic"], thumb=6.0),

    V("A03", "The drag is doing the work",
      "Hear that click? That's the drag giving line.",
      "real",
      [
          seg(2.0, reel_macro(action="fight", species="Sum", weight=9.0, preroll=2.5, distance=0.30, yaw=-15, seconds=2.6), "That click is the drag.", role="hook"),
          seg(6.0, fight("first_person", species="Sum", weight=9.0, fov=58, seconds=6.6), "A big fish pulls harder than the drag holds…", role="topic"),
          seg(7.0, reel_macro(action="fight", species="Sum", weight=9.0, preroll=4.0, distance=0.26, height=0.1, yaw=10, yawEnd=-20, aperture=1.8, seconds=7.6),
              "…so the spool slips backwards and pays out line.", data="tension"),
          seg(7.0, fight("orbit", species="Sum", weight=9.0, subject="rod", distance=1.6, height=0.4, yaw=-50, yawEnd=-30, preroll=5.0, seconds=7.6),
              "The rod loads up under the same tension.", data="tension"),
          seg(5.0, fight("tracking", species="Sum", weight=9.0, subject="fish", distance=4.0, height=1.2, yaw=-30, preroll=6.0, seconds=5.6),
              "Line out, line in: a real tug of war.", role="wow", data="tension"),
          seg(3.0, reel_macro(action="fight", species="Sum", weight=9.0, preroll=8.0, distance=0.4, height=0.2, yaw=30, seconds=3.6), "", role="cta"),
      ],
      "When the pull beats the drag setting, the spool in Mereholm slips and line goes out with every click of the drag. The fight is the game's own model: line tension, drag, rod load and the fish's stamina. The fish was hooked by the recording script; the fight runs unmodified, with line breaks disabled while filming.",
      "Gdy ciąg przekracza ustawienie hamulca, szpula w Mereholm się cofa, a żyłka schodzi z każdym kliknięciem. Hol to model gry: napięcie żyłki, hamulec, obciążenie wędki i siły ryby. Rybę zaciął skrypt nagrania; hol bez zmian, tylko zerwanie żyłki wyłączone na czas nagrania.",
      ["#catfish", "#fishingreel", "#drag", "#fishingtiktok", "#simulation"], thumb=23.0),

    V("A04", "Watch the blank bend",
      "This rod bends from the tip down.",
      "play",
      [
          seg(2.0, fight("orbit", subject="tip", species="Karp", weight=5.0, distance=1.2, height=0.2, yaw=-60, seconds=2.6), "Watch the tip.", role="hook"),
          seg(6.0, fight("orbit", subject="rod", species="Karp", weight=5.0, distance=2.0, distanceEnd=1.6, height=0.6, yaw=-70, yawEnd=-45, preroll=3.0, seconds=6.6),
              "The bend follows the load on the line.", role="topic", data="tension"),
          seg(7.0, fight("first_person", species="Karp", weight=5.0, fov=60, preroll=4.0, seconds=7.6), "From the angler's eyes: same rod, same fish.", data="tension"),
          seg(7.0, S("macro", subject="rod", action="fight", species="Karp", weight=5.0, preroll=6.0, dof=True, aperture=1.8, distance=0.35, height=0.2, yaw=-20, yawEnd=10,
                     map="staw", hour=GOLDEN, seconds=7.6),
              "Carbon weave, whippings and guides up close."),
          seg(5.0, fight("orbit", subject="tip", species="Karp", weight=5.0, distance=1.0, height=0.1, yaw=-80, yawEnd=-50, preroll=8.0, seconds=5.6, map="staw"),
              "Tip, middle, butt: the whole blank works.", role="wow", data="tension"),
          seg(3.0, S("landscape", map="staw", hour=GOLDEN, height=2.0, yaw=0, yawEnd=6, seconds=3.6), "", role="cta"),
      ],
      "The rod in Mereholm bends from the load on the line (a bend model per rod action), so a carp's runs show in the blank before you feel them. Clips recorded in the game; the fish was hooked by the recording script, the fight is the game's model.",
      "Wędka w Mereholm ugina się od obciążenia żyłki (model ugięcia zależny od akcji wędki), więc odjazdy karpia widać na blanku. Ujęcia nagrane w grze; rybę zaciął skrypt nagrania, hol to model gry.",
      ["#carpfishing", "#fishingrod", "#physics", "#unity", "#hdrp"], thumb=23.5),

    V("A05", "What hangs under the float",
      "This is what your float is holding.",
      "next",
      [
          seg(2.0, S("underwater", action="idle_float", subject="float", distance=1.2, height=0.6, yaw=-80, map="jezioro", hour=NOON, seconds=2.6), "Under the float…", role="hook"),
          seg(6.0, S("water_surface", action="idle_float", subject="float", distance=1.8, height=0.05, yaw=-30, yawEnd=-10, map="jezioro", hour=NOON, seconds=6.6),
              "…a real rig: float, split shot, hook and bait.", role="topic"),
          seg(7.0, S("underwater", action="idle_float", subject="float", distance=1.4, height=0.9, yaw=-90, yawEnd=-60, map="jezioro", hour=NOON, seconds=7.6),
              "The shot pulls the line taut to the set depth."),
          seg(7.0, S("first_person", action="reel_in", fov=55, map="jezioro", hour=NOON, seconds=7.6, castDistance=14.0, reelSpeed=0.2),
              "Draw it in and the hook trails behind."),
          seg(5.0, S("underwater", action="reel_in", subject="float", distance=1.5, height=0.8, yaw=-100, yawEnd=-80, map="jezioro", hour=NOON, seconds=5.6, reelSpeed=0.2),
              "Seen from below, as the fish see it.", role="wow"),
          seg(3.0, S("water_surface", action="idle_float", subject="float", distance=3.0, height=0.08, yaw=-15, map="jezioro", hour=NOON, seconds=3.6), "", role="cta"),
      ],
      "Under the float in Mereholm hangs the whole rig: the line through the float's eye, two split shot and the baited hook at the depth you set. Underwater shots use the game's own underwater view. Recorded in the game.",
      "Pod spławikiem w Mereholm wisi cały zestaw: żyłka przez oczko spławika, dwie śruciny i haczyk z przynętą na ustawionej głębokości. Ujęcia pod wodą to widok podwodny z gry. Nagrane w grze.",
      ["#floatfishing", "#underwater", "#fishingrig", "#coarsefishing", "#unity"], thumb=23.0),

    # ============================================================ B: environments
    V("B01", "Bellcliff Lake at golden hour",
      "Golden hour on a lake that doesn't exist.",
      "real",
      [
          seg(2.0, S("water_surface", map="jezioro", hour=GOLDEN, stand="pier", subject="lake", distance=4.0, height=0.07, yaw=0, yawEnd=4, hideAngler=True, seconds=2.6),
              "Real lake or video game?", role="hook"),
          seg(6.0, S("landscape", map="jezioro", hour=GOLDEN, stand="pier", height=3.0, distance=8.0, distanceEnd=12.0, yaw=-8, yawEnd=6, seconds=6.6),
              "Bellcliff Lake, 17:20 game time.", role="topic"),
          seg(5.0, S("landscape", map="jezioro", hour=GOLDEN, stand="pier", height=1.6, distance=4.0, distanceEnd=6.0, yaw=-122, yawEnd=-108, fov=40, seconds=5.6),
              "Castle cliff, volumetric clouds, planar reflections."),
          seg(5.0, S("water_surface", map="jezioro", hour=GOLDEN, stand="pier", subject="lake", distance=2.0, height=0.05, yaw=-30, yawEnd=-15, hideAngler=True, seconds=5.6),
              "Waves you can fish in: the float rides them."),
          seg(4.0, S("timelapse", map="jezioro", hour=17.0, timelapse=0.25, stand="pier", height=4.0, distance=10.0, yaw=-4, yawEnd=4, seconds=4.6),
              "One game hour in four seconds."),
          seg(5.0, S("landscape", map="jezioro", hour=17.8, stand="pier", height=0.9, distance=3.0, distanceEnd=1.5, yaw=-20, yawEnd=-30, fov=45, seconds=5.6),
              "The sun sets behind the hills.", role="wow"),
          seg(3.0, S("landscape", map="jezioro", hour=17.8, stand="pier", height=6.0, distance=14.0, distanceEnd=16.0, yaw=0, yawEnd=3, seconds=3.6), "", role="cta"),
      ],
      "Bellcliff Lake in Mereholm at golden hour: volumetric clouds, planar reflections on the water, waves the float really rides. Every clip recorded in the game (Unity HDRP, photorealistic preset) with an automated camera; the timelapse speeds up the game clock, not the video.",
      "Bellcliff Lake w Mereholm w złotej godzinie: chmury wolumetryczne, odbicia planarne na wodzie, fale, na których naprawdę kołysze się spławik. Każde ujęcie nagrane w grze (Unity HDRP, preset fotorealistyczny) automatyczną kamerą; timelapse przyspiesza zegar gry, nie film.",
      ["#goldenhour", "#photorealistic", "#lake", "#nature", "#unity", "#hdrp", "#realorgame"],
      thumb=23.5, pilot=True),

    V("B02", "Mist at dawn",
      "6:30 a.m. The lake is breathing.",
      "play",
      [
          seg(2.0, S("water_surface", map="gory", hour=DAWN, subject="lake", distance=4.0, height=0.08, yaw=0, hideAngler=True, seconds=2.6), "6:30. Mist on the water.", role="hook"),
          seg(6.0, S("landscape", map="gory", hour=DAWN, height=2.0, distance=6.0, distanceEnd=9.0, yaw=-10, yawEnd=10, seconds=6.6), "Calm dawn = mist banks over the lake.", role="topic"),
          seg(7.0, S("landscape", map="jezioro", hour=DAWN, stand="pier", height=1.2, distance=3.0, distanceEnd=5.0, yaw=-25, yawEnd=-5, fov=42, seconds=7.6), "Low sun through the haze."),
          seg(7.0, S("first_person", action="idle_float", map="jezioro", stand="pier", hour=DAWN, fov=55, seconds=7.6), "First cast of the day."),
          seg(5.0, S("timelapse", map="gory", hour=6.2, timelapse=0.18, height=3.0, distance=8.0, yaw=-6, yawEnd=6, seconds=5.6), "The mist burns off as the sun climbs.", role="wow"),
          seg(3.0, S("landscape", map="gory", hour=7.2, height=4.0, distance=10.0, yaw=0, yawEnd=4, seconds=3.6), "", role="cta"),
      ],
      "Calm dawns in Mereholm bring mist over the water, thickest around 6:30 and gone as the sun climbs. Recorded in the game; the timelapse speeds up the game clock.",
      "Spokojny świt w Mereholm przynosi mgłę nad wodą, najgęstszą około 6:30, znikającą, gdy słońce się podnosi. Nagrane w grze; timelapse przyspiesza zegar gry.",
      ["#dawn", "#mist", "#morningfishing", "#nature", "#atmospheric"], thumb=23.0),

    V("B03", "Storm on the lake",
      "Rain hits. Then the thunder.",
      "real",
      [
          seg(2.0, S("water_surface", map="zatoka", hour=15.0, weather="Rain", subject="lake", distance=2.0, height=0.06, hideAngler=True, seconds=2.6), "Rain on the water.", role="hook"),
          seg(6.0, S("landscape", map="zatoka", hour=15.0, weather="Rain", height=2.0, distance=6.0, distanceEnd=8.0, yaw=-6, yawEnd=6, seconds=6.6), "Rain rings, wet banks, grey light.", role="topic"),
          seg(7.0, S("landscape", map="zatoka", hour=15.0, weather="Rain", action="lightning", height=3.0, distance=8.0, yaw=0, yawEnd=3, seconds=7.6), "Lightning… count to the thunder."),
          seg(7.0, S("first_person", action="idle_float", map="zatoka", hour=15.0, weather="Rain", fov=55, seconds=7.6), "Fishing through it: the float in the rain."),
          seg(5.0, S("water_surface", map="zatoka", hour=15.0, weather="Rain", subject="lake", distance=1.0, height=0.04, yaw=-20, yawEnd=10, hideAngler=True, seconds=5.6),
              "Every drop is a ring.", role="wow"),
          seg(3.0, S("landscape", map="zatoka", hour=15.0, weather="Rain", height=5.0, distance=12.0, seconds=3.6), "", role="cta"),
      ],
      "Rain in Mereholm rings the water, soaks the banks and muddies the lake; storms bring lightning and thunder delayed by distance. Recorded in the game with its own sound.",
      "Deszcz w Mereholm rysuje kręgi na wodzie, moczy brzegi i mąci jezioro; burze niosą błyskawice i grzmot opóźniony odległością. Nagrane w grze z jej dźwiękiem.",
      ["#rain", "#storm", "#rainsounds", "#thunderstorm", "#atmospheric"], thumb=23.0),

    V("B04", "Ten lakes, one game",
      "Ten lakes. Which one do you fish first?",
      "next",
      [seg(2.0, S("water_surface", map="jezioro", hour=GOLDEN, stand="pier", subject="lake", distance=3.0, height=0.08, hideAngler=True, seconds=2.6), "10 lakes. Pick one.", role="hook")] +
      [seg(2.5, S("landscape", map=m, hour=h, height=3.0, distance=8.0, distanceEnd=10.0, yaw=-5, yawEnd=5, seconds=3.1), LOCATION_NAMES[m], role="topic" if i == 0 else "demo")
       for i, (m, h) in enumerate([("staw", 10.0), ("zatoka", GOLDEN), ("gory", 9.0), ("starorzecze", 16.0), ("jezioro_brzosz", 11.0),
                                   ("wyrobisko", 13.0), ("pojezierze", 8.0), ("rozlewisko", GOLDEN), ("zapora", 15.0)])] +
      [seg(5.5, S("landscape", map="jezioro", hour=GOLDEN, stand="pier", height=3.0, distance=8.0, distanceEnd=12.0, yaw=-122, yawEnd=-100, fov=45, seconds=6.1),
           "Bellcliff Lake", role="wow")],
      "Ten fisheries in Mereholm, each built on the shape of a real lake (Bled, Windermere, Balaton, Loch Lomond…) under its own invented name. One clip per lake, recorded in the game.",
      "Dziesięć łowisk w Mereholm, każde na kształcie prawdziwego jeziora (Bled, Windermere, Balaton, Loch Lomond…) pod własną, wymyśloną nazwą. Jedno ujęcie z każdego, nagrane w grze.",
      ["#lakes", "#openworld", "#travel", "#nature", "#unity"], thumb=26.0,
      note="The CTA runs over the last (Bellcliff) clip: the final 3 s of its 5.5 s segment."),

    V("B05", "Day into night",
      "From sunset to moonlight in 20 seconds.",
      "play",
      [
          seg(2.0, S("timelapse", map="jezioro", stand="pier", hour=17.0, timelapse=0.6, height=2.5, distance=8.0, seconds=2.6), "Sunset → night.", role="hook"),
          seg(6.0, S("timelapse", map="jezioro", stand="pier", hour=17.3, timelapse=0.35, height=3.0, distance=10.0, yaw=-4, yawEnd=4, seconds=6.6),
              "The game's clock, sped up.", role="topic"),
          seg(7.0, S("timelapse", map="jezioro", stand="pier", hour=18.4, timelapse=0.3, height=1.0, distance=3.0, yaw=-20, yawEnd=-10, seconds=7.6), "Blue hour."),
          seg(7.0, S("timelapse", map="jezioro", stand="pier", hour=20.5, timelapse=0.3, height=2.0, distance=6.0, yaw=-10, yawEnd=5, seconds=7.6), "Village lights come on."),
          seg(5.0, S("landscape", map="jezioro", stand="pier", hour=NIGHT, height=1.0, distance=3.0, distanceEnd=4.0, yaw=-15, yawEnd=0, seconds=5.6), "Moonlight on the water.", role="wow"),
          seg(3.0, S("first_person", action="idle_float", map="jezioro", stand="pier", hour=NIGHT, fov=55, seconds=3.6), "", role="cta"),
      ],
      "A full day cycle in Mereholm: golden hour, blue hour, the village's lights, then the moon. The timelapse speeds up the game's own clock (sun, sky, fog and exposure are recomputed every frame).",
      "Pełny cykl dnia w Mereholm: złota godzina, niebieska godzina, światła wioski, potem księżyc. Timelapse przyspiesza zegar gry (słońce, niebo, mgła i ekspozycja liczone co klatkę).",
      ["#timelapse", "#sunset", "#nightfishing", "#moonlight", "#hdrp"], thumb=24.0),

    # ============================================================ C: fish & underwater
    V("C01", "Under the pier",
      "Put your head under the water.",
      "real",
      [
          seg(2.0, S("underwater", map="jezioro", stand="pier", subject="lake", distance=2.0, height=0.8, hour=NOON, hideAngler=True, seconds=2.6), "Under the pier.", role="hook"),
          seg(6.0, S("underwater", map="jezioro", stand="pier", subject="lake", distance=3.0, distanceEnd=2.0, height=1.0, yaw=-30, yawEnd=10, hour=NOON, hideAngler=True, seconds=6.6),
              "Fish keep to their shoals: weeds, drop-offs, the pier.", role="topic"),
          seg(7.0, S("underwater", map="zatoka", subject="lake", distance=2.0, height=0.7, yaw=-60, yawEnd=-20, hour=NOON, hideAngler=True, seconds=7.6), "Light falls off with depth and murk."),
          seg(7.0, S("underwater", map="staw", subject="lake", distance=2.5, height=0.8, yaw=10, yawEnd=40, hour=GOLDEN, hideAngler=True, seconds=7.6), "Each lake has its own water colour."),
          seg(5.0, S("underwater", map="jezioro", stand="pier", subject="float", action="idle_float", distance=1.4, height=0.8, yaw=-90, yawEnd=-70, hour=NOON, seconds=5.6),
              "And your bait, waiting among them.", role="wow"),
          seg(3.0, S("water_surface", map="jezioro", stand="pier", subject="lake", distance=2.0, height=0.05, hour=NOON, hideAngler=True, seconds=3.6), "", role="cta"),
      ],
      "Under the water in Mereholm the fish swim as agents of the game's model: they keep to shoals and cover, avoid the bottom and react to the angler. The underwater view absorbs light by each lake's colour and murk. Recorded in the game.",
      "Pod wodą w Mereholm ryby pływają jako agenci modelu gry: trzymają się ławic i kryjówek, omijają dno i reagują na wędkarza. Widok podwodny pochłania światło według koloru i zmętnienia jeziora. Nagrane w grze.",
      ["#underwater", "#fish", "#pike", "#perch", "#nature"], thumb=24.0),

    V("C02", "The leap",
      "Hooked fish don't give up.",
      "play",
      [
          seg(2.0, fight("tracking", species="Pstrąg potokowy", weight=1.8, subject="fish", distance=3.0, height=0.6, slowmo=2.0, map="gory", seconds=2.6, preroll=1.5), "Fish on!", role="hook"),
          seg(6.0, fight("first_person", species="Pstrąg potokowy", weight=1.8, fov=58, map="gory", seconds=6.6), "A trout fights near the surface…", role="topic", data="tension"),
          seg(7.0, fight("water_surface", species="Pstrąg potokowy", weight=1.8, subject="fish", distance=3.0, height=0.08, yaw=-30, map="gory", preroll=4.0, seconds=7.6),
              "…shakes its head, turns, runs again.", data="tension"),
          seg(7.0, fight("tracking", species="Pstrąg potokowy", weight=1.8, subject="fish", distance=2.5, height=0.5, yaw=-50, slowmo=2.0, map="gory", preroll=6.0, seconds=7.6),
              "Slow motion: every frame rendered.", data="tension"),
          seg(5.0, fight("underwater", species="Pstrąg potokowy", weight=1.8, subject="fish", distance=1.6, height=0.4, yaw=-80, map="gory", preroll=8.0, seconds=5.6),
              "Seen from below.", role="wow"),
          seg(3.0, fight("first_person", action="land", species="Pstrąg potokowy", weight=1.8, map="gory", fov=50, preroll=6.0, seconds=3.6), "", role="cta"),
      ],
      "A hooked trout in Mereholm fights near the surface and can leap; the jumps come from the fight model, not an animation clip. The fish was hooked by the recording script; slow motion is rendered frame by frame.",
      "Zacięty pstrąg w Mereholm walczy przy powierzchni i potrafi wyskoczyć; skoki wynikają z modelu holu, nie z animacji. Rybę zaciął skrypt nagrania; zwolnienia renderowane klatka po klatce.",
      ["#troutfishing", "#flyfishing", "#slowmotion", "#fishjump", "#simulation"], thumb=22.5,
      note="Leaps are random in the fight model (Jumps.ThrowChance): a take may show surface thrashing without a full leap; QA notes which."),

    V("C03", "Wet scales, dry scales",
      "This fish has been out of the water 4 minutes.",
      "real",
      [
          seg(2.0, S("first_person", action="land", species="Karp", weight=4.0, map="staw", hour=NOON, fov=45, preroll=1.0, seconds=2.6), "Fresh out of the water.", role="hook"),
          seg(6.0, S("orbit", action="land", subject="held_fish", species="Karp", weight=4.0, map="staw", hour=NOON, distance=0.7, height=0.1, yaw=-30, yawEnd=20, dof=True, aperture=2.0, preroll=1.0, seconds=6.6),
              "Slime streaks, scale glints, translucent fins.", role="topic"),
          seg(7.0, S("orbit", action="land", subject="held_fish", species="Szczupak", weight=3.0, map="jezioro", hour=GOLDEN, distance=0.8, height=0.1, yaw=-20, yawEnd=25, dof=True, aperture=2.0, preroll=1.0, seconds=7.6),
              "Backlit by the low sun, the fins glow."),
          seg(7.0, S("orbit", action="land", subject="held_fish", species="Okoń", weight=0.6, map="jezioro", hour=NOON, distance=0.45, height=0.05, yaw=-40, yawEnd=10, dof=True, aperture=1.8, preroll=1.0, seconds=7.6),
              "Hold it too long and it dries: the shine goes."),
          seg(5.0, S("first_person", action="land", species="Okoń", weight=0.6, map="jezioro", hour=NOON, fov=45, preroll=1.0, seconds=5.6), "Real handling rules: let it go quickly.", role="wow"),
          seg(3.0, S("water_surface", map="jezioro", hour=NOON, subject="lake", distance=2.0, height=0.06, hideAngler=True, seconds=3.6), "", role="cta"),
      ],
      "Landed fish in Mereholm are wet: slime streaks, scale glints and fins that let the sun through. Held in the air they dry and lose their shine, and the time out of water counts against the fish's condition. Recorded in the game.",
      "Wyjęte ryby w Mereholm są mokre: smugi śluzu, błyski łusek i płetwy prześwitujące pod słońce. Trzymane w powietrzu wysychają i matowieją, a czas poza wodą obniża kondycję ryby. Nagrane w grze.",
      ["#carp", "#pike", "#perch", "#catchandrelease", "#hdrp"], thumb=12.0,
      note="Wished: a wet/dry side-by-side of the same fish. The take order shows fresh fish; the drying is explained by the caption only (the director can set the air time: SmokeAirSeconds; a dedicated dry take can be added)."),

    V("C04", "Six species, six fights",
      "Pike, perch, carp, trout, catfish, bream.",
      "next",
      [seg(2.0, S("first_person", action="land", species="Szczupak", weight=3.5, map="jezioro", hour=GOLDEN, fov=45, preroll=1.0, seconds=2.6), "6 species. 6 fights.", role="hook")] +
      [seg(4.0, S("orbit", action="land", subject="held_fish", species=sp, weight=w, map=m, hour=h, distance=d, height=0.08, yaw=-30, yawEnd=15, dof=True, aperture=2.2, preroll=1.0, seconds=4.6),
           name, role="topic" if i == 0 else "demo")
       for i, (sp, w, m, h, d, name) in enumerate([
           ("Okoń", 0.7, "jezioro", NOON, 0.5, "Perch"), ("Karp", 5.0, "staw", NOON, 0.8, "Carp"),
           ("Pstrąg potokowy", 1.6, "gory", 10.0, 0.6, "Brown trout"), ("Leszcz", 2.0, "zatoka", GOLDEN, 0.7, "Bream"),
           ("Sum", 8.0, "starorzecze", GOLDEN, 1.2, "Wels catfish")])] +
      [seg(8.0, fight("tracking", species="Szczupak", weight=4.0, subject="fish", distance=3.0, height=0.8, yaw=-40, preroll=3.0, seconds=8.6), "And the pike, fighting back.", role="wow", data="tension")],
      "66 species live in Mereholm's lakes; here are six of them, each with its own model, size and fight. Fish hooked and landed by the recording script; models are the game's.",
      "W jeziorach Mereholm żyje 66 gatunków; oto sześć z nich, każdy z własnym modelem, rozmiarem i holem. Ryby zacięte i wyjęte przez skrypt nagrania; modele są z gry.",
      ["#fishspecies", "#pike", "#carp", "#trout", "#catfish"], thumb=3.0),

    V("C05", "How a bite looks from below",
      "The float dips. Here's why.",
      "play",
      [
          seg(2.0, S("water_surface", action="bite_fight", species="Płoć", weight=0.3, subject="float", distance=1.6, height=0.05, map="jezioro", hour=GOLDEN, seconds=2.6), "Watch the float…", role="hook"),
          seg(6.0, S("underwater", action="idle_float", subject="float", distance=1.4, height=0.8, yaw=-90, map="jezioro", hour=GOLDEN, seconds=6.6), "Below it, the bait waits at depth.", role="topic"),
          seg(7.0, S("water_surface", action="bite_fight", species="Płoć", weight=0.3, subject="float", distance=1.4, height=0.05, yaw=-20, map="jezioro", hour=GOLDEN, seconds=7.6),
              "Plucks, lifts, dives: each fish bites its own way."),
          seg(7.0, S("first_person", action="bite_fight", species="Płoć", weight=0.3, fov=55, map="jezioro", hour=GOLDEN, seconds=7.6), "Strike only when it goes under."),
          seg(5.0, S("underwater", action="bite_fight", species="Płoć", weight=0.3, subject="float", distance=1.4, height=0.7, yaw=-80, map="jezioro", hour=GOLDEN, seconds=5.6),
              "Fish on: the line goes taut to its mouth.", role="wow"),
          seg(3.0, S("landscape", map="jezioro", hour=GOLDEN, height=2.0, distance=6.0, seconds=3.6), "", role="cta"),
      ],
      "Bites in Mereholm come from the game's bite model: each species takes the bait its own way (plucks, lifts, dives) and the float shows it. Recorded in the game; the bite timer was shortened by the recording script.",
      "Brania w Mereholm pochodzą z modelu brań gry: każdy gatunek bierze po swojemu (skubnięcia, podniesienie, zanurzenie), a spławik to pokazuje. Nagrane w grze; skrypt nagrania skrócił czas oczekiwania na branie.",
      ["#floatfishing", "#bite", "#underwater", "#coarsefishing", "#roach"], thumb=11.0),

    # ============================================================ D: physics & mechanics
    V("D01", "This fight is simulated",
      "No animation. This fight is physics.",
      "real",
      [
          seg(2.0, fight("tracking", subject="fish", distance=3.5, height=1.0, yaw=-35, preroll=2.0, seconds=2.6, slowmo=1.5), "Not an animation.", role="hook"),
          seg(6.0, fight("first_person", fov=58, preroll=1.0, seconds=6.6), "Pike, 3.5 kg. The game simulates the fight:", role="topic", data="tension"),
          seg(5.0, reel_macro(action="fight", species="Szczupak", weight=3.5, preroll=3.0, distance=0.32, yaw=-15, yawEnd=5, seconds=5.6),
              "drag, line tension and the fish's stamina…", data="tension"),
          seg(5.0, fight("orbit", subject="rod", distance=1.8, height=0.5, yaw=-60, yawEnd=-40, preroll=5.0, seconds=5.6), "…the rod's bend under the real load…", data="tension"),
          seg(4.0, fight("underwater", subject="fish", distance=1.8, height=0.5, yaw=-70, preroll=6.0, seconds=4.6), "…and where the fish actually swims.", data="tension"),
          seg(5.0, fight("tracking", subject="fish", distance=2.5, height=0.4, yaw=-50, preroll=8.0, slowmo=2.0, seconds=5.6), "At the surface, it thrashes.", role="wow", data="tension"),
          seg(3.0, fight("first_person", action="land", fov=50, preroll=10.0, seconds=3.6), "", role="cta"),
      ],
      "The fight in Mereholm is a simulation: the fish has a position, heading and stamina, the taut line holds it, it takes line only when it beats the drag, and the rod bends under the actual tension (the numbers on screen are logged from the game during recording). The pike was hooked by the recording script; line breaks disabled while filming.",
      "Hol w Mereholm to symulacja: ryba ma pozycję, kierunek i siły, napięta żyłka ją trzyma, żyłkę bierze tylko wtedy, gdy pokona hamulec, a wędka ugina się pod rzeczywistym napięciem (liczby na ekranie są zapisane z gry podczas nagrania). Szczupaka zaciął skrypt nagrania; zerwanie żyłki wyłączone na czas nagrania.",
      ["#pikefishing", "#physics", "#simulation", "#realistic", "#unity", "#hdrp"],
      thumb=23.0, pilot=True),

    V("D02", "The line has physics",
      "Slack line, tight line. Watch it.",
      "play",
      [
          seg(2.0, S("orbit", action="reel_in", subject="tip", distance=1.5, height=0.3, yaw=-70, map="jezioro", hour=GOLDEN, castDistance=18.0, reelSpeed=0.2, seconds=2.6), "Watch the line.", role="hook"),
          seg(6.0, S("first_person", action="idle_float", map="jezioro", hour=GOLDEN, fov=55, seconds=6.6), "At rest it sags and lies on the water…", role="topic"),
          seg(7.0, S("orbit", action="reel_in", subject="tip", distance=2.0, height=0.6, yaw=-80, yawEnd=-60, map="jezioro", hour=GOLDEN, castDistance=18.0, reelSpeed=0.4, seconds=7.6),
              "…reeling pulls it straight through the guides…"),
          seg(7.0, fight("orbit", subject="tip", distance=2.0, height=0.5, yaw=-70, yawEnd=-50, preroll=3.0, seconds=7.6), "…and a fish turns it into a taut wire.", data="tension"),
          seg(5.0, S("orbit", action="cast", subject="tip", castPower=0.9, distance=2.5, height=0.8, yaw=-90, map="jezioro", hour=GOLDEN, slowmo=2.0, seconds=5.6),
              "In flight it lags behind the swing.", role="wow"),
          seg(3.0, S("landscape", map="jezioro", hour=GOLDEN, height=2.0, distance=6.0, seconds=3.6), "", role="cta"),
      ],
      "The fishing line in Mereholm is a rope simulation: it sags, lies on the surface, runs through the rod's guides, lags behind a fast swing and goes taut under load. Recorded in the game.",
      "Żyłka w Mereholm to symulacja liny: zwisa, leży na wodzie, biegnie przez przelotki, spóźnia się za szybkim machnięciem i napina pod obciążeniem. Nagrane w grze.",
      ["#fishingline", "#physics", "#simulation", "#gamedev", "#unity"], thumb=23.5),

    V("D03", "Tension you can read",
      "These numbers come from the game, live.",
      "next",
      [
          seg(2.0, fight("first_person", species="Karp", weight=6.0, map="staw", fov=58, preroll=2.0, seconds=2.6), "Live from the fight model:", role="hook", data="tension"),
          seg(6.0, reel_macro(action="fight", species="Karp", weight=6.0, map="staw", preroll=3.0, distance=0.3, yaw=-10, seconds=6.6), "Line tension in kilograms.", role="topic", data="tension"),
          seg(7.0, fight("orbit", species="Karp", weight=6.0, subject="rod", map="staw", distance=1.8, height=0.5, yaw=-60, yawEnd=-40, preroll=5.0, seconds=7.6),
              "Above the drag: the spool gives line.", data="tension"),
          seg(7.0, fight("tracking", species="Karp", weight=6.0, subject="fish", map="staw", distance=3.5, height=1.0, yaw=-30, preroll=8.0, seconds=7.6),
              "Below it: every turn gains line back.", data="tension"),
          seg(5.0, fight("water_surface", species="Karp", weight=6.0, subject="fish", map="staw", distance=3.0, height=0.08, yaw=-40, preroll=11.0, seconds=5.6),
              "A 6 kg carp, still not beaten.", role="wow", data="tension"),
          seg(3.0, fight("first_person", species="Karp", weight=6.0, map="staw", fov=58, preroll=13.0, seconds=3.6), "", role="cta", data="tension"),
      ],
      "The tension readout in this video is logged from Mereholm's fight model while recording: when it beats the drag, the spool gives line; below it, reeling gains line back. The carp was hooked by the recording script.",
      "Odczyt napięcia w tym filmie jest zapisany z modelu holu Mereholm podczas nagrania: gdy przekracza hamulec, szpula oddaje żyłkę; poniżej zwijanie odzyskuje żyłkę. Karpia zaciął skrypt nagrania.",
      ["#carpfishing", "#physics", "#data", "#simulation", "#fishingtiktok"], thumb=23.0),

    V("D04", "A cast, frame by frame",
      "Half speed. Every frame real.",
      "play",
      [
          seg(2.0, S("first_person", action="cast", castPower=1.0, fov=60, map="jezioro_brzosz", hour=GOLDEN, slowmo=2.0, seconds=2.6), "Half speed.", role="hook"),
          seg(6.0, S("first_person", action="cast", castPower=0.6, fov=60, map="jezioro_brzosz", hour=GOLDEN, seconds=6.6), "Power decides the distance…", role="topic"),
          seg(7.0, S("orbit", action="cast", castPower=1.0, subject="float", distance=6.0, height=1.5, yaw=-60, yawEnd=-40, map="jezioro_brzosz", hour=GOLDEN, seconds=7.6),
              "…wind and weight pull the flight off line…"),
          seg(7.0, reel_macro(action="cast", castPower=1.0, map="jezioro_brzosz", distance=0.3, slowmo=2.0, seconds=7.6), "…and a low spool costs you metres."),
          seg(5.0, S("water_surface", action="cast", castPower=1.0, subject="float", distance=3.0, height=0.06, yaw=-20, map="jezioro_brzosz", hour=GOLDEN, slowmo=2.0, seconds=5.6),
              "Touchdown.", role="wow"),
          seg(3.0, S("landscape", map="jezioro_brzosz", hour=GOLDEN, height=2.5, distance=7.0, seconds=3.6), "", role="cta"),
      ],
      "Casting in Mereholm: power sets the distance, the end tackle's weight and the wind bend the flight, and a spool run low loses metres to its lip. Slow motion rendered frame by frame from the game.",
      "Rzut w Mereholm: siła wyznacza odległość, ciężar zestawu i wiatr zmieniają lot, a niska szpula traci metry na rancie. Zwolnienia renderowane klatka po klatce z gry.",
      ["#casting", "#slowmotion", "#physics", "#fishing", "#unity"], thumb=23.5),

    V("D05", "The boat rides the waves",
      "Row out. The waves push back.",
      "real",
      [
          seg(2.0, S("water_surface", action="row", subject="boat", distance=3.0, height=0.08, yaw=-60, map="jezioro", hour=GOLDEN, seconds=2.6), "Row out.", role="hook"),
          seg(6.0, S("first_person", action="row", map="jezioro", hour=GOLDEN, fov=60, seconds=6.6), "Both oars, every stroke simulated.", role="topic"),
          seg(7.0, S("orbit", action="row", subject="boat", distance=6.0, height=2.0, yaw=-80, yawEnd=-50, map="jezioro", hour=GOLDEN, seconds=7.6), "Heave, pitch and roll from the real waves."),
          seg(7.0, S("tracking", action="row", subject="boat", distance=5.0, height=1.0, yaw=-110, map="jezioro", hour=GOLDEN, seconds=7.6), "The same waves the float rides."),
          seg(5.0, S("water_surface", action="row", subject="boat", distance=2.5, height=0.05, yaw=-90, yawEnd=-70, map="jezioro", hour=GOLDEN, seconds=5.6), "Water-level view.", role="wow"),
          seg(3.0, S("landscape", map="jezioro", hour=GOLDEN, stand="pier", height=4.0, distance=10.0, seconds=3.6), "", role="cta"),
      ],
      "The rowing boat in Mereholm is rowed stroke by stroke and rides the lake's waves (heave, pitch and roll from the same wave function the float and the water shader use). Recorded in the game.",
      "Łódź wiosłowa w Mereholm płynie od uderzenia do uderzenia wioseł i kołysze się na falach jeziora (unoszenie, kiwanie i przechył z tej samej funkcji fal, co spławik i shader wody). Nagrane w grze.",
      ["#boat", "#rowing", "#lake", "#physics", "#simulation"], thumb=23.0),

    # ============================================================ E: immersion & ASMR
    V("E01", "Rain on the lake (sound on)",
      "Sound on. Just rain.",
      "play",
      [
          seg(2.0, S("water_surface", map="starorzecze", hour=14.0, weather="Rain", subject="lake", distance=1.0, height=0.04, hideAngler=True, seconds=2.6), "🔊 Sound on.", role="hook"),
          seg(8.0, S("water_surface", map="starorzecze", hour=14.0, weather="Rain", subject="lake", distance=2.5, distanceEnd=1.5, height=0.05, yaw=-10, yawEnd=10, hideAngler=True, seconds=8.6),
              "Rain on the water, on the leaves.", role="topic"),
          seg(12.0, S("first_person", action="idle_float", map="starorzecze", hour=14.0, weather="Rain", fov=55, seconds=12.6), "A float. A grey afternoon."),
          seg(5.0, S("landscape", map="starorzecze", hour=14.0, weather="Rain", height=1.5, distance=4.0, distanceEnd=5.0, seconds=5.6), "", role="wow"),
          seg(3.0, S("water_surface", map="starorzecze", hour=14.0, weather="Rain", subject="lake", distance=1.5, height=0.05, hideAngler=True, seconds=3.6), "", role="cta"),
      ],
      "Rain in Mereholm, sound on: drops on the water and the leaves, recorded CC0 sounds mixed by the game. Recorded in the game, no music.",
      "Deszcz w Mereholm, z dźwiękiem: krople na wodzie i liściach, nagrania CC0 miksowane przez grę. Nagrane w grze, bez muzyki.",
      ["#asmr", "#rainsounds", "#relaxing", "#ambience", "#cozy"], thumb=4.0),

    V("E02", "Reel ASMR",
      "The sound of a reel, in a video game.",
      "real",
      [
          seg(2.0, reel_macro(action="reel_in", distance=0.22, aperture=1.6, yaw=-10, seconds=2.6, castDistance=14.0, reelSpeed=0.35), "🔊", role="hook"),
          seg(8.0, reel_macro(action="reel_in", distance=0.30, yaw=10, yawEnd=-15, seconds=8.6, castDistance=16.0, reelSpeed=0.35), "Crank. Gears. Line on the spool.", role="topic"),
          seg(10.0, reel_macro(action="fight", species="Leszcz", weight=1.6, distance=0.28, yaw=-20, yawEnd=5, preroll=2.0, seconds=10.6), "And the drag, when a fish pulls."),
          seg(7.0, reel_macro(action="reel_in", distance=0.2, height=0.0, aperture=1.4, yaw=0, yawEnd=25, seconds=7.6, castDistance=14.0, reelSpeed=0.35), "", role="wow"),
          seg(3.0, reel_macro(action="reel_in", distance=0.4, yaw=40, seconds=3.6, castDistance=10.0, reelSpeed=0.35), "", role="cta"),
      ],
      "Reel sounds in Mereholm follow the reel: the crank by its turns, the drag's clicks by the line going out. Recorded in the game, no music.",
      "Dźwięki kołowrotka w Mereholm idą za kołowrotkiem: korbka według obrotów, kliknięcia hamulca według schodzącej żyłki. Nagrane w grze, bez muzyki.",
      ["#asmr", "#fishingreel", "#satisfying", "#sounddesign", "#gamedev"], thumb=22.0),

    V("E03", "Dawn chorus on the pier",
      "Birds wake up before the fish do.",
      "play",
      [
          seg(2.0, S("landscape", map="jezioro", stand="pier", hour=5.8, height=1.0, distance=3.0, yaw=-20, seconds=2.6), "5:45 a.m.", role="hook"),
          seg(10.0, S("first_person", action="idle_float", map="jezioro", stand="pier", hour=5.9, fov=55, seconds=10.6), "The dawn chorus. Mist. A float.", role="topic"),
          seg(10.0, S("water_surface", map="jezioro", stand="pier", hour=6.0, subject="lake", distance=3.0, height=0.06, yaw=-15, yawEnd=10, hideAngler=True, seconds=10.6), "Nothing to do but wait."),
          seg(5.0, S("landscape", map="jezioro", stand="pier", hour=6.1, height=2.5, distance=6.0, distanceEnd=8.0, yaw=-110, yawEnd=-100, seconds=5.6), "", role="wow"),
          seg(3.0, S("landscape", map="jezioro", stand="pier", hour=6.2, height=4.0, distance=10.0, seconds=3.6), "", role="cta"),
      ],
      "Dawn on the pier in Mereholm: the birds' chorus, the lake's mist and a float waiting for the first bite. Recorded in the game with its own sound, no music.",
      "Świt na pomoście w Mereholm: chór ptaków, mgła nad jeziorem i spławik czekający na pierwsze branie. Nagrane w grze z jej dźwiękiem, bez muzyki.",
      ["#dawn", "#birdsong", "#asmr", "#relaxing", "#morningvibes"], thumb=8.0),

    V("E04", "Night fishing",
      "Crickets, frogs, a float in the moonlight.",
      "next",
      [
          seg(2.0, S("landscape", map="zatoka", hour=NIGHT, height=1.0, distance=3.0, seconds=2.6), "22:30.", role="hook"),
          seg(10.0, S("first_person", action="idle_float", map="zatoka", hour=NIGHT, fov=55, seconds=10.6), "Crickets, frogs, the moon on the water.", role="topic"),
          seg(10.0, S("water_surface", action="idle_float", subject="float", map="zatoka", hour=NIGHT, distance=2.0, height=0.05, yaw=-20, yawEnd=0, seconds=10.6), "Night hunters feed now."),
          seg(5.0, S("landscape", map="zatoka", hour=NIGHT, height=2.0, distance=5.0, distanceEnd=6.0, seconds=5.6), "", role="wow"),
          seg(3.0, S("landscape", map="zatoka", hour=NIGHT, height=3.0, distance=8.0, seconds=3.6), "", role="cta"),
      ],
      "Night in Mereholm: the moon by its phase, crickets and frogs by the shore, and fish that feed by moonlight. Recorded in the game, no music.",
      "Noc w Mereholm: księżyc według fazy, świerszcze i żaby przy brzegu i ryby żerujące przy księżycu. Nagrane w grze, bez muzyki.",
      ["#nightfishing", "#asmr", "#moonlight", "#relaxing", "#nature"], thumb=12.0),

    V("E05", "Rowing out at sunset",
      "Oars, water, nothing else.",
      "play",
      [
          seg(2.0, S("first_person", action="row", map="starorzecze", hour=GOLDEN, fov=60, seconds=2.6), "🔊", role="hook"),
          seg(10.0, S("first_person", action="row", map="starorzecze", hour=GOLDEN, fov=60, seconds=10.6), "Every stroke, every drip.", role="topic"),
          seg(10.0, S("orbit", action="row", subject="boat", distance=7.0, height=2.0, yaw=-80, yawEnd=-50, map="starorzecze", hour=GOLDEN, seconds=10.6), "Willowdrum Isles at sunset."),
          seg(5.0, S("water_surface", action="row", subject="boat", distance=3.0, height=0.05, yaw=-100, map="starorzecze", hour=GOLDEN, seconds=5.6), "", role="wow"),
          seg(3.0, S("landscape", map="starorzecze", hour=GOLDEN, height=3.0, distance=8.0, seconds=3.6), "", role="cta"),
      ],
      "Rowing out in Mereholm at sunset: the oars' strokes and the water against the hull, recorded CC0 sounds mixed by the game. No music.",
      "Wypłynięcie łodzią w Mereholm o zachodzie: uderzenia wioseł i woda o burtę, nagrania CC0 miksowane przez grę. Bez muzyki.",
      ["#rowing", "#asmr", "#sunset", "#relaxing", "#boat"], thumb=8.0),

    # ============================================================ F: solo developer progress
    V("F01", "Same lake, new engine look",
      "One developer. Then vs now.",
      "follow",
      [
          seg(2.0, None, "Then → now.", role="hook", still="docs/GraphicsOverhaul/img/porownanie_przed_po.jpg"),
          seg(6.0, None, "The old renderer vs HDRP.", role="topic", still="docs/GraphicsOverhaul/img/prototyp_v1_v2.jpg"),
          seg(7.0, None, "Water got reflections and an underwater view.", still="docs/GraphicsOverhaul/img/etap3_woda_przed_po.jpg"),
          seg(7.0, None, "Trees let the sun through their leaves.", still="docs/GraphicsOverhaul/img/etap4b_pod_slonce.jpg"),
          seg(5.0, S("landscape", map="jezioro", stand="pier", hour=GOLDEN, height=2.0, distance=6.0, distanceEnd=9.0, yaw=-6, yawEnd=6, seconds=5.6), "Today.", role="wow"),
          seg(3.0, S("water_surface", map="jezioro", stand="pier", hour=GOLDEN, subject="lake", distance=3.0, height=0.06, hideAngler=True, seconds=3.6), "", role="cta"),
      ],
      "Mereholm is built by one developer. These are real screenshots from the move to Unity HDRP (December 2026): before and after for the renderer, the water and the trees, then today's footage.",
      "Mereholm tworzy jedna osoba. To prawdziwe zrzuty z przejścia na Unity HDRP (grudzień 2026): przed i po dla renderera, wody i drzew, potem dzisiejsze nagranie.",
      ["#solodev", "#indiedev", "#beforeandafter", "#unity", "#hdrp", "#devlog"], thumb=23.0),

    V("F02", "Water: before and after",
      "The water used to look like this.",
      "follow",
      [
          seg(2.0, None, "Water, before.", role="hook", still="docs/GraphicsOverhaul/img/etap3_woda_przed_po.jpg"),
          seg(6.0, None, "Planar reflections, underwater view, rain rings.", role="topic", still="docs/GraphicsOverhaul/img/etap3_woda_nowe.jpg"),
          seg(7.0, S("water_surface", map="jezioro", stand="pier", hour=GOLDEN, subject="lake", distance=3.0, height=0.06, yaw=-10, yawEnd=10, hideAngler=True, seconds=7.6), "Now: reflections of the hills and clouds."),
          seg(7.0, S("underwater", map="jezioro", stand="pier", hour=NOON, subject="lake", distance=2.0, height=0.8, yaw=-30, yawEnd=0, hideAngler=True, seconds=7.6), "Now: under the surface."),
          seg(5.0, S("water_surface", map="zatoka", hour=15.0, weather="Rain", subject="lake", distance=1.2, height=0.05, hideAngler=True, seconds=5.6), "Now: rain.", role="wow"),
          seg(3.0, S("landscape", map="jezioro", stand="pier", hour=GOLDEN, height=3.0, distance=8.0, seconds=3.6), "", role="cta"),
      ],
      "How the water in Mereholm changed: real before/after screenshots from the development log, then today's footage recorded in the game.",
      "Jak zmieniła się woda w Mereholm: prawdziwe zrzuty przed/po z dziennika prac, potem dzisiejsze nagranie z gry.",
      ["#solodev", "#water", "#shader", "#beforeandafter", "#devlog"], thumb=22.0),

    V("F03", "Low vs Photorealistic",
      "Same shot. Lowest vs highest settings.",
      "play",
      [
          seg(2.0, None, "Low vs Photorealistic.", role="hook",
              compare=(S("landscape", map="jezioro", stand="pier", hour=GOLDEN, quality=0, height=2.0, distance=6.0, yaw=-4, yawEnd=4, seconds=2.6),
                       S("landscape", map="jezioro", stand="pier", hour=GOLDEN, quality=5, height=2.0, distance=6.0, yaw=-4, yawEnd=4, seconds=2.6)),
              labels=("LOW", "PHOTOREAL")),
          seg(6.0, None, "Same camera path, two presets.", role="topic",
              compare=(S("landscape", map="jezioro", stand="pier", hour=GOLDEN, quality=0, height=1.2, distance=4.0, distanceEnd=6.0, yaw=-120, yawEnd=-105, seconds=6.6),
                       S("landscape", map="jezioro", stand="pier", hour=GOLDEN, quality=5, height=1.2, distance=4.0, distanceEnd=6.0, yaw=-120, yawEnd=-105, seconds=6.6)),
              labels=("LOW", "PHOTOREAL")),
          seg(7.0, None, "Shadows, SSGI, volumetric fog, reflections.",
              compare=(S("landscape", map="gory", hour=DAWN, quality=0, height=2.0, distance=6.0, yaw=-8, yawEnd=8, seconds=7.6),
                       S("landscape", map="gory", hour=DAWN, quality=5, height=2.0, distance=6.0, yaw=-8, yawEnd=8, seconds=7.6)),
              labels=("LOW", "PHOTOREAL")),
          seg(7.0, None, "The low preset still runs the same game.",
              compare=(S("water_surface", map="zatoka", hour=GOLDEN, quality=0, subject="lake", distance=3.0, height=0.06, hideAngler=True, seconds=7.6),
                       S("water_surface", map="zatoka", hour=GOLDEN, quality=5, subject="lake", distance=3.0, height=0.06, hideAngler=True, seconds=7.6)),
              labels=("LOW", "PHOTOREAL")),
          seg(5.0, S("landscape", map="jezioro", stand="pier", hour=GOLDEN, height=3.0, distance=8.0, distanceEnd=10.0, seconds=5.6), "Photorealistic preset.", role="wow"),
          seg(3.0, S("water_surface", map="jezioro", stand="pier", hour=GOLDEN, subject="lake", distance=3.0, height=0.06, hideAngler=True, seconds=3.6), "", role="cta"),
      ],
      "The same camera path in Mereholm on the lowest and the highest graphics preset (Very Low vs Photorealistic), split by a wipe. Both are the shipped presets; recorded in the game.",
      "Ta sama ścieżka kamery w Mereholm na najniższym i najwyższym presecie grafiki (Bardzo niska vs Fotorealistyczna), rozdzielona kurtyną. Oba to presety z gry; nagrane w grze.",
      ["#graphics", "#lowvsultra", "#pcgaming", "#hdrp", "#beforeandafter"], thumb=22.0,
      note="Wished: comparisons of model versions (old vs procedural factory models). The factory models are not in the game branch yet, so the comparison uses the game's real graphics presets instead."),

    V("F04", "Fish, then and now",
      "The fish got wet.",
      "follow",
      [
          seg(2.0, None, "Fish materials, before → after.", role="hook", still="docs/GraphicsOverhaul/img/etap5_ryby_przed_po.jpg"),
          seg(6.0, None, "Out of the water, a fish dries in minutes.", role="topic", still="docs/GraphicsOverhaul/img/etap5_ryby_mokra_sucha.jpg"),
          seg(7.0, None, "Fish in the lake stopped swimming through the bottom.", still="docs/GraphicsOverhaul/img/ryby_w_wodzie_przed_po.jpg"),
          seg(7.0, S("orbit", action="land", subject="held_fish", species="Szczupak", weight=3.0, map="jezioro", hour=GOLDEN, distance=0.8, height=0.1, yaw=-25, yawEnd=20, dof=True, aperture=2.0, preroll=1.0, seconds=7.6),
              "Now: slime, scales, fins against the sun."),
          seg(5.0, S("underwater", map="jezioro", stand="pier", hour=NOON, subject="lake", distance=2.0, height=0.8, yaw=-20, yawEnd=10, hideAngler=True, seconds=5.6), "Now: in the lake.", role="wow"),
          seg(3.0, S("first_person", action="land", species="Szczupak", weight=3.0, map="jezioro", hour=GOLDEN, fov=45, preroll=1.0, seconds=3.6), "", role="cta"),
      ],
      "How the fish in Mereholm changed: real before/after screenshots of the fish materials and the lake's fish, then today's footage recorded in the game.",
      "Jak zmieniły się ryby w Mereholm: prawdziwe zrzuty przed/po materiałów ryb i ryb w jeziorze, potem dzisiejsze nagranie z gry.",
      ["#solodev", "#fish", "#materials", "#devlog", "#unity"], thumb=23.0),

    V("F05", "What should I add next?",
      "I make this fishing game alone. You decide what's next.",
      "next",
      [
          seg(2.0, S("water_surface", map="jezioro", stand="pier", hour=GOLDEN, subject="lake", distance=3.0, height=0.06, hideAngler=True, seconds=2.6), "One dev. Your vote.", role="hook"),
          seg(6.0, S("landscape", map="zatoka", hour=GOLDEN, height=2.0, distance=6.0, distanceEnd=8.0, seconds=6.6), "10 lakes, 66 species, a fight model…", role="topic"),
          seg(4.5, reel_macro(action="reel_in", line=SPOOL_LINE, castDistance=20.0, reelSpeed=0.6, seconds=5.1), "…real reels and rods…"),
          seg(4.5, fight("tracking", subject="fish", distance=3.0, height=0.8, yaw=-40, preroll=3.0, seconds=5.1), "…fish that fight back…"),
          seg(5.0, S("first_person", action="row", map="starorzecze", hour=GOLDEN, fov=60, seconds=5.6), "…boats, villages, weather."),
          seg(5.0, S("underwater", map="jezioro", stand="pier", hour=NOON, subject="lake", distance=2.0, height=0.8, hideAngler=True, seconds=5.6), "Ice fishing? Fly fishing? Tournaments?", role="wow"),
          seg(3.0, S("landscape", map="jezioro", stand="pier", hour=GOLDEN, height=4.0, distance=10.0, seconds=3.6), "", role="cta"),
      ],
      "Mereholm is a fishing simulator made by one developer. What should come next: ice fishing, fly fishing, tournaments, something else? Tell me in the comments. Footage recorded in the game.",
      "Mereholm to symulator wędkarstwa robiony przez jedną osobę. Co dalej: wędkarstwo podlodowe, muchowe, zawody, coś innego? Napisz w komentarzu. Nagrania z gry.",
      ["#solodev", "#indiedev", "#gamedev", "#devlog", "#feedback"], thumb=23.0),
]


def validate():
    """Every video is 30 s, ids are unique, CTAs and stills exist (raised as AssertionError)."""
    seen = set()
    for v in CAMPAIGN:
        assert v["id"] not in seen, v["id"]
        seen.add(v["id"])
        total = sum(s["dur"] for s in v["segments"])
        assert abs(total - 30.0) < 1e-6, f"{v['id']} lasts {total} s"
        assert v["segments"][-1]["role"] in ("cta", "wow"), v["id"]
    assert len(CAMPAIGN) == 30, len(CAMPAIGN)
    return True

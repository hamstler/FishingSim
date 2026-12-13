"""Builds Fishfold's recorded sounds (unity/Assets/Resources/Sounds/*.ogg) from the CC0 freesound recordings.

Every source is listed in assets/sounds/CREDITS.md (freesound id, author, licence). The recordings themselves are not
in the repository: fetch the HQ previews named there (https://cdn.freesound.org/previews/<id/1000>/<id>_<user>-hq.ogg,
saved as <id>_<author>.ogg) into one folder, then run headless with Blender's Python (numpy + audaspace):

  blender -b --factory-startup --python tools/audio/build_sounds.py -- DOWNLOAD_DIR OUT_DIR

What it does per sound: cuts the chosen stretch, takes out the rumble under 35 Hz (wind 70 Hz), mixes to mono where
the game plays it as a point in the world, normalises (loops to an RMS of -24 dBFS, one-shots to a peak of -3 dBFS, a
soft limit at -1 dBFS), gives one-shots short fades, crossfades a loop's end into its start (seamless) and writes
Vorbis OGG. Steps, splashes, croaks and oar strokes are sliced into single events; the drag's ratchet clicks into
grains that the synth plays once a tooth (sfx_drag_ticks, now from the reel set below).

The reel set (2026-12-13; CC0 and CC BY recordings, the authors of the CC BY ones are credited in CREDITS.md and in the
game's credits): the crank slow and fast, the drag's ratchet slow / medium / fast and its single clicks, the drag knob's
detents, the bail opening and closing, rod swishes, the line whirring off the spool, the splashes of a lure, a float
and a feeder and the line creaking under load. Each entry names its stretch, the channel(s) to keep, a high-pass, and
where the recording has a steady noise floor, a stretch of that noise for spectral subtraction. Loops end where their
loudness pattern best matches their start (the ratchet's and the crank's rhythm runs on across the seam) and crossfade
there. Build only this set from its own folder (the older sources need not be present):

  blender -b --factory-startup --python tools/audio/build_sounds.py -- REEL_DIR OUT_DIR --only reel

Every reel file is described (source, stretch, treatment) in docs/audio/DZWIEKI_KOLOWROTKA_W_GRZE.md.
"""
import os
import sys

import aud
import numpy as np

LOOP_RMS = -24.0
SHOT_PEAK = -3.0
LIMIT = 10 ** (-1.0 / 20)

# name, source, start, end, mono, kind (loop / shot), crossfade (loops), high-pass Hz
SOUNDS = [
    # the reel and the line
    ("loop_reel_crank", "509902_tosha73", 9.95, 16.64, True, "loop", 0.12, 60),
    ("loop_reel_drag", "507099_paulprit", 1.0, 8.4, True, "loop", 0.25, 60),
    ("loop_line_out", "725425_mwchristian95", 0.2, 3.5, True, "loop", 0.3, 120),
    ("sfx_drag_burst", "563556_paulprit", 0.0, 2.8, True, "shot", 0, 60),
    ("sfx_rod_swish", "60006_qubodup", 0.0, 0.42, True, "shot", 0, 60),
    ("sfx_cast_throw", "464697_BranndyBottle", 0.05, 0.75, True, "shot", 0, 50),
    ("sfx_bobber_hit", "464697_BranndyBottle", 0.92, 1.22, True, "shot", 0, 50),
    ("sfx_plop", "853279_el_boss", 0.0, 0.4, True, "shot", 0, 50),
    # water
    ("amb_shore", "568819_TRP", 12.0, 48.0, True, "loop", 2.0, 35),
    ("amb_lake", "614299_TheFlyFishingFilmmaker", 40.0, 100.0, False, "loop", 3.0, 35),
    ("amb_hull", "637945_kyles", 2.0, 46.0, True, "loop", 2.0, 35),
    # birds, wind, night, rain
    ("amb_birds_dawn", "745273_SamsterBirdies", 130.0, 200.0, False, "loop", 3.0, 200),
    ("amb_birds_day", "613995_Villehardt", 270.0, 330.0, False, "loop", 3.0, 200),
    ("amb_wind_trees", "123911_alienistcog", 90.0, 150.0, False, "loop", 4.0, 70),
    ("amb_wind_reeds", "844604_Funkelfang", 1.0, 61.0, False, "loop", 3.0, 70),
    ("amb_frogs", "233404_oliver1206", 160.0, 230.0, True, "loop", 3.0, 80),
    ("amb_crickets", "181362_chris_dagorne", 10.0, 70.0, True, "loop", 3.0, 500),
    ("amb_rain", "200273_jmbphilmes", 5.0, 85.0, True, "loop", 3.0, 60),
    ("amb_rain_leaves", "678435_Borgory", 160.0, 230.0, False, "loop", 3.0, 60),
    ("amb_fire", "62487_moxobna", 20.0, 60.0, True, "loop", 2.0, 60),
    # storms
    ("sfx_thunder_1", "347562_mikala_oidua", 0.55, 18.5, False, "shot", 0, 20),
    ("sfx_thunder_2", "581125_Fission9", 3.5, 20.4, False, "shot", 0, 20),
    ("sfx_thunder_3", "486557_xUMR", 0.7, 20.0, False, "shot", 0, 20),
    # fish and the landing net
    ("sfx_fish_1", "507091_paulprit", 1.0, 2.25, True, "shot", 0, 60),
    ("sfx_fish_2", "507091_paulprit", 2.2, 3.5, True, "shot", 0, 60),
    ("sfx_fish_3", "507091_paulprit", 3.55, 4.95, True, "shot", 0, 60),
    ("sfx_fish_4", "507092_paulprit", 0.4, 2.2, True, "shot", 0, 60),
    ("sfx_fish_5", "507093_paulprit", 0.3, 1.75, True, "shot", 0, 60),
    ("sfx_fish_6", "507093_paulprit", 1.75, 2.9, True, "shot", 0, 60),
    ("sfx_fish_jump", "507091_paulprit", 0.95, 3.45, True, "shot", 0, 60),
    ("sfx_net", "581580_paulprit", 0.0, 4.5, True, "shot", 0, 60),
    # single frog calls
    ("sfx_frog_1", "532235_shaunhillyard", 2.0, 2.7, True, "shot", 0, 120),
    ("sfx_frog_2", "532235_shaunhillyard", 5.0, 5.7, True, "shot", 0, 120),
    ("sfx_frog_3", "532235_shaunhillyard", 8.1, 9.2, True, "shot", 0, 120),
    ("sfx_frog_4", "532235_shaunhillyard", 11.85, 13.6, True, "shot", 0, 120),
    ("sfx_frog_5", "532235_shaunhillyard", 22.05, 23.5, True, "shot", 0, 120),
    ("sfx_frog_6", "532235_shaunhillyard", 34.1, 37.6, True, "shot", 0, 120),
]

# footsteps: one file per surface, sliced at the steps (silence between them)
STEPS = [
    ("grass", "521587_Fission9"),
    ("gravel", "521588_Fission9"),
    ("wood", "521589_Fission9"),
    ("stone", "521590_Fission9"),
]
OARS = "588307_Fenodyrie"


def load(folder, source):
    s = aud.Sound(os.path.join(folder, source + ".ogg"))
    rate = int(s.specs[0])
    d = np.asarray(s.data(), dtype=np.float32)
    if d.ndim == 1:
        d = d[:, None]
    if rate > 48000:  # 96 kHz: halve in the spectrum (no aliasing)
        d = resample(d, rate, 48000)
        rate = 48000
    return d, rate


def resample(d, rate, to):
    n = int(round(len(d) * to / rate))
    spec = np.fft.rfft(d, axis=0)
    keep = n // 2 + 1
    return (np.fft.irfft(spec[:keep], n=n, axis=0) * (n / len(d))).astype(np.float32)


def highpass(d, rate, hz):
    if hz <= 0:
        return d
    spec = np.fft.rfft(d, axis=0)
    f = np.fft.rfftfreq(len(d), 1.0 / rate)
    # a gentle 4th-order-like slope round the cutoff
    gain = 1.0 / np.sqrt(1.0 + (hz / np.maximum(f, 1e-3)) ** 8)
    return np.fft.irfft(spec * gain[:, None], n=len(d), axis=0).astype(np.float32)


def soft_limit(d):
    a = np.abs(d)
    over = a > LIMIT * 0.9
    t = LIMIT * 0.9
    out = d.copy()
    out[over] = np.sign(d[over]) * (t + (LIMIT - t) * np.tanh((a[over] - t) / (LIMIT - t)))
    return out


def fades(d, rate, fin=0.004, fout=0.05):
    n_in, n_out = max(1, int(rate * fin)), max(1, int(rate * fout))
    n_in, n_out = min(n_in, len(d) // 4), min(n_out, len(d) // 2)
    d = d.copy()
    d[:n_in] *= np.linspace(0, 1, n_in)[:, None]
    d[-n_out:] *= np.linspace(1, 0, n_out)[:, None] ** 2
    return d


def loop(d, rate, xfade):
    """The last xfade seconds fade (equal power) into the first ones: the clip ends where it begins."""
    x = int(rate * xfade)
    body = d[:-x].copy()
    t = np.linspace(0, 1, x)[:, None]
    body[:x] = d[:x] * np.sin(t * np.pi / 2) + d[-x:] * np.cos(t * np.pi / 2)
    return body


def normalise(d, kind):
    if kind == "loop":
        rms = np.sqrt((d ** 2).mean()) + 1e-9
        d = d * (10 ** (LOOP_RMS / 20) / rms)
    else:
        d = d * (10 ** (SHOT_PEAK / 20) / (np.abs(d).max() + 1e-9))
    return soft_limit(d)


def write(out, name, d, rate):
    d = np.ascontiguousarray(d.astype(np.float32))
    ch = aud.CHANNELS_MONO if d.shape[1] == 1 else aud.CHANNELS_STEREO
    bitrate = 96000 if d.shape[1] == 1 else 160000
    path = os.path.join(out, name + ".ogg")
    aud.Sound.buffer(d, rate).write(path, rate=rate, channels=ch, format=aud.FORMAT_FLOAT32,
                                    container=aud.CONTAINER_OGG, codec=aud.CODEC_VORBIS, bitrate=bitrate)
    rms = 20 * np.log10(np.sqrt((d ** 2).mean()) + 1e-9)
    print(f"  {name}: {len(d) / rate:.2f} s, {d.shape[1]} ch, {rate} Hz, rms {rms:.1f} dB, peak {20 * np.log10(np.abs(d).max() + 1e-9):.1f} dB, {os.path.getsize(path) // 1024} KB")


def envelope(m, rate, step):
    w = int(rate * step)
    n = len(m) // w
    return np.sqrt((m[: n * w].reshape(n, w) ** 2).mean(axis=1) + 1e-12), w


def events(m, rate, min_gap, rise_db=12.0):
    """Starts of loud events (50 ms windows rise_db over the quiet floor), at least min_gap apart."""
    env, w = envelope(m, rate, 0.05)
    floor = np.percentile(env, 25)
    hot = env > floor * 10 ** (rise_db / 20)
    starts = []
    for i in range(1, len(env)):
        if hot[i] and not hot[i - 1] and (not starts or (i * w - starts[-1]) / rate >= min_gap):
            starts.append(i * w)
    return starts


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    folder, out = args[0], args[1]
    os.makedirs(out, exist_ok=True)
    if "--only" in args and args[args.index("--only") + 1] == "reel":
        build_reel(folder, out)
        return
    reel_dir = args[args.index("--reel-dir") + 1] if "--reel-dir" in args else folder
    for name, source, a, b, mono, kind, xf, hp in SOUNDS:
        d, rate = load(folder, source)
        d = d[int(a * rate): int(b * rate)]
        if mono:
            d = d.mean(axis=1, keepdims=True)
        d = highpass(d, rate, hp)
        d = loop(d, rate, xf) if kind == "loop" else fades(d, rate)
        write(out, name, normalise(d, kind), rate)

    # footsteps: each step from its start to the next one's
    for surface, source in STEPS:
        d, rate = load(folder, source)
        m = highpass(d.mean(axis=1, keepdims=True), rate, 50)
        starts = events(m[:, 0], rate, 0.3, 18.0)
        for k, s in enumerate(starts):
            e = starts[k + 1] if k + 1 < len(starts) else len(m)
            step = m[max(0, s - int(0.01 * rate)): min(e - int(0.03 * rate), s + int(0.55 * rate))]
            write(out, f"sfx_step_{surface}_{k + 1}", normalise(fades(step, rate, 0.003, 0.08), "shot"), rate)

    # oar strokes: the loudest events of a lazy row (dips and rowlock knocks), 1.1 s each
    d, rate = load(folder, OARS)
    m = highpass(d.mean(axis=1, keepdims=True), rate, 60)
    env, w = envelope(m[:, 0], rate, 0.05)
    order = np.argsort(env)[::-1]
    picked = []
    for i in order:
        if len(picked) == 8:
            break
        if all(abs(int(i) - p) * 0.05 > 1.6 for p in picked) and 0.3 < i * 0.05 < len(m) / rate - 1.2:
            picked.append(int(i))
    for k, i in enumerate(sorted(picked)):
        s = i * w - int(0.25 * rate)
        write(out, f"sfx_oar_{k + 1}", normalise(fades(m[s: s + int(1.1 * rate)], rate, 0.02, 0.35), "shot"), rate)

    # the crank's rhythm: one turn of the handle is the strongest repeat of the loop's loudness (0.25-1.5 s)
    d, rate = load(folder, "509902_tosha73")
    m = d[int(9.95 * rate): int(17.05 * rate)].mean(axis=1)
    env, _ = envelope(m, rate, 0.01)
    env = env - env.mean()
    ac = np.correlate(env, env, "full")[len(env) - 1:]
    lo, hi = 25, 150
    lag = lo + int(np.argmax(ac[lo:hi]))
    print(f"  crank: one turn every {lag * 0.01:.2f} s = {1 / (lag * 0.01):.2f} turns a second (Sound.CrankBaseTurns)")
    build_reel(reel_dir, out)


# ---------------------------------------------------------------------------------------------- the reel set
# name, source, start, end, channels ("M" = both averaged, "L"), kind, crossfade (loops), high-pass Hz, noise stretch
REEL_SOUNDS = [
    # the crank: an old spinning reel turned slowly (~36 ticks a second) and fast (~110): the same reel, about 45
    # ticks a turn, so the slow loop is 0.8 turns a second and the fast one 2.4 (Sound.CrankSlowTurns/FastTurns)
    ("loop_reel_crank_slow", "716634_AudioPapkin", 8.0, 11.6, "M", "loop", 0.2, 200, None),
    ("loop_reel_crank_fast", "716635_AudioPapkin", 0.02, 1.46, "M", "loop", 0.15, 200, None),
    # the drag's ratchet: a spinning reel's clicker at ~45 clicks a second, a spinning reel's front drag giving line at
    # ~118 and a fly reel's ratchet running at ~200 (Sound.DragSlowRate/MidRate/FastRate)
    ("loop_reel_drag_slow", "789553_Omiranda14", 0.4, 4.5, "M", "loop", 0.2, 150, None),
    ("loop_reel_drag_mid", "486167_Ruben_Uitenweerde", 23.7, 25.4, "M", "loop", 0.25, 300, (19.0, 21.5)),
    ("loop_reel_drag_fast", "507070_paulprit", 1.0, 3.6, "M", "loop", 0.25, 150, None),
    # the line whirring off the spool in the cast (the spool's whirr; its hum under 800 Hz is cut)
    ("loop_line_spool", "95564_j1987", 5.7, 7.0, "M", "loop", 0.2, 800, None),
    # the bail: a lighter double snap (open) and the heavier triple snap of the wire falling over (close)
    ("sfx_bail_open", "486167_Ruben_Uitenweerde", 13.70, 13.98, "M", "shot", 0, 300, (19.0, 21.5)),
    ("sfx_bail_close", "486167_Ruben_Uitenweerde", 22.08, 22.42, "M", "shot", 0, 300, (19.0, 21.5)),
    # splashes: a lure with a sinker, a stone for the feeder
    ("sfx_lure_splash", "849752_JoelMcDaniel", 0.0, 0.68, "M", "shot", 0, 70, None),
    ("sfx_feeder_splash", "404829_nilbul", 0.0, 0.87, "M", "shot", 0, 50, None),
    # a taut nylon line creaking
    ("sfx_line_creak", "450849_kyles", 0.45, 1.25, "M", "shot", 0, 300, None),
]
# swishes of a rod (start, end): the five cleanest of many swings
SWISHES = ("371313_Mrthenoronha", [(2.55, 3.15), (3.85, 4.5), (5.1, 5.85), (14.55, 15.2), (15.88, 16.4)])
# small plops of pebbles into a pond: the float landing
PLOPS = ("682165_HenKonen", [(8.6, 8.95), (9.44, 9.78), (3.38, 3.75), (6.25, 6.58), (7.22, 7.56)])
# the drag knob turned detent by detent (each click rings the spool for ~0.15 s)
KNOB = ("789552_Omiranda14", 0.6, 5.0, 6)
# the ratchet's single clicks (the synth plays one a tooth on a slow run)
TICKS = ("789553_Omiranda14", 0.4, 4.5, 12)
TICK_SECONDS = 0.02


def channels(d, how):
    if how == "L" or d.shape[1] == 1:
        return d[:, :1]
    return d.mean(axis=1, keepdims=True)


def denoise(d, rate, noise, strength=1.6, floor=0.12):
    """Spectral subtraction: each bin keeps what stands over the noise stretch's mean level (smoothed over 3 frames)."""
    n, hop = 2048, 512
    win = np.hanning(n).astype(np.float32)

    def frames(x):
        k = max(1, 1 + (len(x) - n) // hop)
        return np.stack([x[i * hop: i * hop + n] * win for i in range(k)]), k

    out = np.zeros_like(d)
    for c in range(d.shape[1]):
        x = np.concatenate([np.zeros(n, np.float32), d[:, c], np.zeros(n, np.float32)])    # padded: every sample gets whole frames
        nf, _ = frames(noise[:, c])
        prof = np.abs(np.fft.rfft(nf, axis=1)).mean(axis=0)
        xf, k = frames(x)
        X = np.fft.rfft(xf, axis=1)
        g = np.clip(1.0 - strength * prof / (np.abs(X) + 1e-12), floor, 1.0)
        g = np.maximum(g, np.concatenate([g[:1], g[:-1]]) * 0.6)    # soften the gate's edges in time
        g = (np.concatenate([g[:1], g[:-1]]) + g + np.concatenate([g[1:], g[-1:]])) / 3
        y = np.fft.irfft(X * g, n=n, axis=1) * win
        acc = np.zeros(len(x), np.float32)
        norm = np.zeros(len(x), np.float32)
        for i in range(k):
            acc[i * hop: i * hop + n] += y[i]
            norm[i * hop: i * hop + n] += win ** 2
        out[:, c] = (acc / np.maximum(norm, 1e-3))[n: n + len(d)]
    return out


def loop_matched(d, rate, xfade, search=0.3):
    """Ends the loop where the last xfade seconds' loudness pattern best matches the first ones', then crossfades."""
    x = int(rate * xfade)
    w = max(1, int(rate * 0.005))
    m = d[:, 0]

    def env(seg):
        k = len(seg) // w
        return np.sqrt((seg[: k * w].reshape(k, w) ** 2).mean(axis=1) + 1e-12)

    head = env(m[:x])
    head = (head - head.mean()) / (head.std() + 1e-9)
    best, best_end = -2.0, len(m)
    for end in range(len(m), len(m) - int(rate * search), -w):
        tail = env(m[end - x: end])
        tail = (tail - tail.mean()) / (tail.std() + 1e-9)
        k = min(len(head), len(tail))
        c = float((head[:k] * tail[:k]).mean())
        if c > best:
            best, best_end = c, end
    body = loop(d[:best_end], rate, xfade)
    return body, best, (len(m) - best_end) / rate


def seam(d, rate):
    """The loudness step across the loop's seam (last 50 ms against the first 50 ms), dB."""
    k = int(rate * 0.05)
    a = np.sqrt((d[-k:] ** 2).mean()) + 1e-9
    b = np.sqrt((d[:k] ** 2).mean()) + 1e-9
    return 20 * np.log10(b / a)


def slice_events(m, rate, a, b, count, length, pre=0.005, rise_db=15.0, min_gap=0.12):
    """The count loudest events between a and b seconds, each from just before its onset for length seconds."""
    seg = m[int(a * rate): int(b * rate)]
    starts = events(seg, rate, min_gap, rise_db)
    picked = []
    for s0 in starts:
        e = seg[s0: s0 + int(length * rate)]
        picked.append((float(np.abs(e).max()), s0))
    picked = sorted(sorted(picked, reverse=True)[:count], key=lambda p: p[1])
    return [seg[max(0, s0 - int(pre * rate)): s0 + int(length * rate)] for _, s0 in picked], [a + s0 / rate for _, s0 in picked]


def build_reel(folder, out):
    print("reel set:")
    for name, source, a, b, how, kind, xf, hp, noise in REEL_SOUNDS:
        d, rate = load(folder, source)
        full = channels(d, how)
        seg = full[int(a * rate): int(b * rate)]
        if noise is not None:
            seg = denoise(seg, rate, full[int(noise[0] * rate): int(noise[1] * rate)])
        seg = highpass(seg, rate, hp)
        if kind == "loop":
            seg, match, cut = loop_matched(seg, rate, xf)
            seg = normalise(seg, kind)
            print(f"    loop seam: rhythm match {match:.2f} (ended {cut:.3f} s early), loudness step {seam(seg, rate):+.1f} dB")
        else:
            seg = normalise(fades(seg, rate, 0.003, 0.06), kind)
        write(out, name, seg, rate)

    source, cuts = SWISHES
    d, rate = load(folder, source)
    m = highpass(channels(d, "M"), rate, 120)
    for k, (a, b) in enumerate(cuts):
        write(out, f"sfx_rod_swish_{k + 1}", normalise(fades(m[int(a * rate): int(b * rate)], rate, 0.01, 0.12), "shot"), rate)

    source, cuts = PLOPS
    d, rate = load(folder, source)
    m = highpass(channels(d, "M"), rate, 80)
    for k, (a, b) in enumerate(cuts):
        write(out, f"sfx_float_plop_{k + 1}", normalise(fades(m[int(a * rate): int(b * rate)], rate, 0.003, 0.08), "shot"), rate)

    source, a, b, count = KNOB
    d, rate = load(folder, source)
    m = highpass(channels(d, "M"), rate, 300)[:, 0]
    clicks, at = slice_events(m, rate, a, b, count, 0.16)
    print("    knob clicks at " + ", ".join(f"{t:.2f}" for t in at))
    for k, c in enumerate(clicks):
        write(out, f"sfx_drag_knob_{k + 1}", normalise(fades(c[:, None], rate, 0.002, 0.06), "shot"), rate)

    # the ratchet's single clicks: the sharpest isolated ones, TICK_SECONDS each, back to back
    source, a, b, count = TICKS
    d, rate = load(folder, source)
    m = highpass(channels(d, "M"), rate, 400)[int(a * rate): int(b * rate), 0]
    mag = np.abs(m)
    grain = int(TICK_SECONDS * rate)
    pre = int(0.002 * rate)
    quiet = int(0.012 * rate)
    peaks = []
    for i in np.argsort(mag)[::-1]:
        if len(peaks) == count:
            break
        if i < quiet or i + grain > len(m):
            continue
        if all(abs(int(i) - p) > grain for p in peaks) and mag[i - quiet: i - pre].max(initial=0) < mag[i] / 3:
            peaks.append(int(i))
    grains = []
    for p in sorted(peaks):
        g = m[p - pre: p - pre + grain].copy()
        g *= np.exp(-np.linspace(0, 5, grain))
        g[:pre] *= np.linspace(0, 1, pre)
        grains.append(g / (np.abs(g).max() + 1e-9) * 10 ** (SHOT_PEAK / 20))
    write(out, "sfx_drag_ticks", np.concatenate(grains)[:, None], rate)
    print(f"    ticks: {len(grains)} grains of {grain} samples at {rate} Hz ({TICK_SECONDS * 1000:.0f} ms each)")


main()

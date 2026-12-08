"""Builds Fishfold's recorded sounds (unity/Assets/Resources/Sounds/*.ogg) from the CC0 freesound recordings.

Every source is listed in assets/sounds/CREDITS.md (freesound id, author, licence). The recordings themselves are not
in the repository: fetch the HQ previews named there (https://cdn.freesound.org/previews/<id/1000>/<id>_<user>-hq.ogg,
saved as <id>_<author>.ogg) into one folder, then run headless with Blender's Python (numpy + audaspace):

  blender -b --factory-startup --python tools/audio/build_sounds.py -- DOWNLOAD_DIR OUT_DIR

What it does per sound: cuts the chosen stretch, takes out the rumble under 35 Hz (wind 70 Hz), mixes to mono where
the game plays it as a point in the world, normalises (loops to an RMS of -24 dBFS, one-shots to a peak of -3 dBFS, a
soft limit at -1 dBFS), gives one-shots short fades, crossfades a loop's end into its start (seamless) and writes
Vorbis OGG. Steps, splashes, croaks and oar strokes are sliced into single events; the drag's ratchet clicks into
grains (sfx_drag_ticks: 30 ms each, back to back) that the synth plays once a tooth.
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
    ("amb_pier", "438839_craigsmith", 8.0, 68.0, True, "loop", 2.0, 35),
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
TICKS = "482762_craigsmith"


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

    # the drag's ratchet: the sharpest single clicks, 30 ms grains back to back (sfx_drag_ticks)
    d, rate = load(folder, TICKS)
    m = highpass(d.mean(axis=1, keepdims=True), rate, 400)[:, 0]
    a = np.abs(m)
    grain = int(0.03 * rate)
    pre = int(0.002 * rate)
    peaks = []
    for i in np.argsort(a)[::-1]:
        if len(peaks) == 12:
            break
        if i < pre or i + grain > len(m):
            continue
        if all(abs(int(i) - p) > grain for p in peaks):
            # isolated: the 30 ms before it are quieter than a third of the click
            if a[max(0, i - grain): i - pre].max(initial=0) < a[i] / 3:
                peaks.append(int(i))
    grains = []
    for p in sorted(peaks):
        g = m[p - pre: p - pre + grain].copy()
        g *= np.exp(-np.linspace(0, 6, grain))
        g[: pre] *= np.linspace(0, 1, pre)
        grains.append(g / (np.abs(g).max() + 1e-9) * 10 ** (SHOT_PEAK / 20))
    write(out, "sfx_drag_ticks", np.concatenate(grains)[:, None], rate)
    print(f"  ticks: {len(grains)} grains of {grain} samples at {rate} Hz")

    # the crank's rhythm: one turn of the handle is the strongest repeat of the loop's loudness (0.25-1.5 s)
    d, rate = load(folder, "509902_tosha73")
    m = d[int(9.95 * rate): int(17.05 * rate)].mean(axis=1)
    env, _ = envelope(m, rate, 0.01)
    env = env - env.mean()
    ac = np.correlate(env, env, "full")[len(env) - 1:]
    lo, hi = 25, 150
    lag = lo + int(np.argmax(ac[lo:hi]))
    print(f"  crank: one turn every {lag * 0.01:.2f} s = {1 / (lag * 0.01):.2f} turns a second (Sound.CrankBaseTurns)")


main()

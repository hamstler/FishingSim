"""Prints each downloaded sound's length, level and loud events (onsets), to pick cuts for build_sounds.py.

Run headless with Blender's Python (numpy + audaspace):
  blender -b --factory-startup --python tools/audio/analyse_sounds.py -- DOWNLOAD_DIR [file ...]
"""
import os
import sys

import aud
import numpy as np


def load(path):
    s = aud.Sound(path)
    rate = int(s.specs[0])
    d = s.data().astype(np.float32)
    if d.ndim == 1:
        d = d[:, None]
    return d, rate


def db(x):
    return 20.0 * np.log10(max(float(x), 1e-9))


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    folder = args[0]
    names = args[1:] or sorted(f for f in os.listdir(folder) if f.endswith(".ogg"))
    for name in names:
        d, rate = load(os.path.join(folder, name))
        mono = d.mean(axis=1)
        win = rate // 20  # 50 ms
        n = len(mono) // win
        env = np.sqrt((mono[: n * win].reshape(n, win) ** 2).mean(axis=1) + 1e-12)
        floor = np.percentile(env, 20)
        # onsets: 50 ms windows 9 dB over the floor that rise 6 dB over the previous window
        ons = [i * 0.05 for i in range(1, n) if env[i] > floor * 2.8 and env[i] > env[i - 1] * 2.0]
        merged = []
        for t in ons:
            if not merged or t - merged[-1] > 0.15:
                merged.append(t)
        print(f"{name}: {len(mono) / rate:.1f}s {rate}Hz ch{d.shape[1]} peak {db(np.abs(d).max()):.1f} rms {db(np.sqrt((mono ** 2).mean())):.1f} floor {db(floor):.1f}")
        if len(merged) <= 40:
            print("   onsets:", " ".join(f"{t:.2f}" for t in merged))
        # loudness per 5 s block for long files (to find calm, clean stretches)
        if len(mono) / rate > 20:
            blk = rate * 5
            k = len(mono) // blk
            print("   5s rms:", " ".join(f"{db(np.sqrt((mono[i * blk:(i + 1) * blk] ** 2).mean())):.0f}" for i in range(k)))


main()

"""Moves each fishery's village onto its 1:1 terrain (the villages came from the old invented maps: on the real lakes
up to half of the houses stood in the water or on steep banks).

    python -I tools/terrain/fit_village.py [fishery ...] [--dry]

The whole layout (PlazaCenter, Streets, every Buildings entry but the rowboats, which stay on their beach) is turned and
moved as one piece, so the village keeps its streets and squares. Searched: a turn of -90..90 deg and a move within
220 m of the pier; scored by
- water: every pad (BuildingSpec.PadRadius, props 1.5 m) sampled at its centre and 8 points round it must stand on
  dry land at least 1 m above the water and 3 m back from the shore (a heavy penalty per building that does not);
- level: the height spread under each pad (squared), and every building's height against the square's (one village,
  one level, not a staircase);
- reach: the square 25-150 m from the pier, the way from the pier's end (0, 6) to the square over dry land.
Writes the moved lists into data/locations/<id>.tres and docs/terrain/<id>.md, then run tools/unity/tres_to_json.py.
"""
import math
import os
import re
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TERRAIN = ROOT / "unity" / "Assets" / "StreamingAssets" / "Terrain"

PAD = {
    "tackle": 9, "general": 9, "office": 9, "bait": 7, "fishbuyer": 7, "market": 8, "house": 8, "boathouse": 8,
    "redhouse": 8, "cabin": 7, "stonehouse": 7, "smokehouse": 4.5, "markettent": 4, "tent": 3.5, "stall": 3,
    "well": 2.5, "barn": 10, "windmill": 6, "busstop": 4,
}


def load(fid):
    with open(TERRAIN / fid / "surface.ffh", "rb") as f:
        _, x0, z0, step, w, h = struct.unpack("<Iiiiii", f.read(24))
        height = np.frombuffer(f.read(4 * w * h), "<f4").reshape(h, w).astype(np.float32)
        shore = np.frombuffer(f.read(4 * w * h), "<f4").reshape(h, w).astype(np.float32)
    return x0, z0, step, height, shore


def sampler(t):
    x0, z0, step, height, shore = t

    def at(x, z):
        i = np.clip(np.rint((x - x0) / step).astype(int), 0, height.shape[1] - 1)
        j = np.clip(np.rint((z - z0) / step).astype(int), 0, height.shape[0] - 1)
        return height[j, i], shore[j, i]
    return at


def parse_list(text, key):
    m = re.search(rf"(?m)^{key} = PackedStringArray\((.*)\)$", text)
    return re.findall(r'"([^"]*)"', m.group(1)) if m else []


def parse_vec(text, key):
    m = re.search(rf"(?m)^{key} = Vector2\(([-\d.]+), ([-\d.]+)\)$", text)
    return (float(m.group(1)), float(m.group(2))) if m else (0.0, 20.0)


def fmt(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def fit(fid, dry=False):
    path = ROOT / "data" / "locations" / f"{fid}.tres"
    text = path.read_text(encoding="utf-8")
    plaza = np.array(parse_vec(text, "PlazaCenter"))
    streets = [list(map(float, s.split(","))) for s in parse_list(text, "Streets")]
    buildings = [s.split(",") for s in parse_list(text, "Buildings")]
    t = load(fid)
    at = sampler(t)

    moved = [b for b in buildings if b[0] != "boat"]
    pos = np.array([[float(b[1]), float(b[2])] for b in moved])
    rad = np.array([PAD.get(b[0], 1.5) for b in moved])
    ring = np.array([[0, 0]] + [[math.cos(a), math.sin(a)] for a in np.linspace(0, 2 * math.pi, 8, endpoint=False)])
    # every building's sample points relative to the layout's origin: (buildings, 9, 2)
    pts = pos[:, None, :] + ring[None, :, :] * rad[:, None, None]
    walk = np.linspace(0, 1, 24)

    def score(theta, tx, tz):
        c, s = math.cos(theta), math.sin(theta)
        rot = np.array([[c, s], [-s, c]])           # (x, z) -> (x c + z s, -x s + z c): Unity's yaw +theta
        p = pts @ rot.T + (tx, tz)
        h, sd = at(p[..., 0], p[..., 1])
        sq = plaza @ rot.T + (tx, tz)
        hp, _ = at(np.array(sq[0]), np.array(sq[1]))
        # the shore distance is signed (negative on land in FFH2): keep 3 m back from the water
        wet = ((h.min(axis=1) < 1.0) | (sd.max(axis=1) > -3.0)).sum()
        spread = (h.max(axis=1) - h.min(axis=1))
        cost = 400.0 * wet + (spread ** 2).sum() + 0.08 * ((h[:, 0] - hp) ** 2).sum()
        d = math.hypot(sq[0], sq[1] - 6.0)
        cost += 0.15 * max(0.0, 25.0 - d) ** 2 + 0.05 * max(0.0, d - 150.0) ** 2 + 0.02 * d
        wx = walk * sq[0]
        wz = 6.0 + walk * (sq[1] - 6.0)
        hw, _ = at(wx, wz)
        cost += 300.0 * (hw[3:] < 0.3).sum()
        return cost, wet

    best = (float("inf"), 0, 0.0, 0.0, 0.0)
    for theta in np.radians(np.arange(-90, 91, 10)):
        for tx in np.arange(-220, 221, 8):
            for tz in np.arange(-220, 221, 8):
                if math.hypot(tx, tz) > 220:
                    continue
                c, w = score(theta, tx, tz)
                if c < best[0]:
                    best = (c, w, theta, tx, tz)
    # refine round the best
    _, _, th0, x0, z0 = best
    for theta in th0 + np.radians(np.arange(-6, 6.1, 2)):
        for tx in x0 + np.arange(-8, 8.1, 2):
            for tz in z0 + np.arange(-8, 8.1, 2):
                c, w = score(theta, tx, tz)
                if c < best[0]:
                    best = (c, w, theta, tx, tz)
    cost, wet, theta, tx, tz = best
    before_cost, before_wet = score(0.0, 0.0, 0.0)
    c, s = math.cos(theta), math.sin(theta)

    def tr(x, z):
        return x * c + z * s + tx, -x * s + z * c + tz

    deg = math.degrees(theta)
    out = []
    for b in buildings:
        if b[0] == "boat":
            out.append(",".join(b))
            continue
        x, z = tr(float(b[1]), float(b[2]))
        rest = [b[0], fmt(x), fmt(z)]
        if len(b) > 3:
            rest.append(fmt((float(b[3]) + deg) % 360.0))
        out.append(",".join(rest))
    new_streets = []
    for a in streets:
        x1, z1 = tr(a[0], a[1])
        x2, z2 = tr(a[2], a[3])
        new_streets.append(",".join(fmt(v) for v in (x1, z1, x2, z2)))
    px, pz = tr(plaza[0], plaza[1])
    report = (f"{fid}: turned {deg:+.0f} deg, moved ({tx:+.0f}, {tz:+.0f}) m; buildings off dry level ground "
              f"{before_wet} -> {wet} of {len(moved)}; score {before_cost:.0f} -> {cost:.0f}")
    print(report)
    if dry:
        return
    def plist(items):
        return "PackedStringArray(" + ", ".join(f'"{i}"' for i in items) + ")"
    text = re.sub(r"(?m)^PlazaCenter = .*$", f"PlazaCenter = Vector2({fmt(px)}, {fmt(pz)})", text)
    text = re.sub(r"(?m)^Streets = .*$", lambda m: "Streets = " + plist(new_streets), text)
    text = re.sub(r"(?m)^Buildings = .*$", lambda m: "Buildings = " + plist(out), text)
    path.write_text(text, encoding="utf-8", newline="\n")
    doc = ROOT / "docs" / "terrain" / f"{fid}.md"
    if doc.exists():
        body = doc.read_text(encoding="utf-8")
        body = re.sub(r"\n## Village fit\n.*?(?=\n## |\Z)", "", body, flags=re.S)
        body = body.rstrip("\n") + f"\n\n## Village fit\n\n`tools/terrain/fit_village.py`: {report}.\n"
        doc.write_text(body, encoding="utf-8", newline="\n")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry" in sys.argv
    ids = args or sorted(p.name for p in TERRAIN.iterdir() if (p / "surface.ffh").exists())
    for fid in ids:
        if (ROOT / "data" / "locations" / f"{fid}.tres").exists():
            fit(fid, dry)


if __name__ == "__main__":
    main()

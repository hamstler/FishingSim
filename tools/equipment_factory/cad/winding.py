"""The line wound on the empty spool: a separate mesh of revolution made from the spool's winding parameters and the
fill (0..1 of LineCapacity). The spool model never contains line; at fill 0 there is no mesh at all.

Same volume law as the game (unity/Assets/Scripts/Core/Physics/SpoolCapacity.cs):
    capacity  L = pi (Rmax^2 - r^2) W k / (pi d^2 / 4)            k = 0.85 (packing of the turns)
    radius    rho(f) = sqrt(r^2 + f (Rmax^2 - r^2))                f = line on the spool / L
with r the core's (mean) radius, Rmax = the lip's radius less FrontLipClearance, W the winding's width.
The wound body's ends are rounded where the turns stop short of the lips (a real spool's winding is not a sharp
cylinder); the taper of the core (WindingTaper) is followed underneath.

    python -I tools/equipment_factory/cad/winding.py PARTS_DIR [fills...]   (reads parts.json "_winding", writes
    Line_<pct>.glb next to the parts, in the SpoolPivot's frame like the spool)
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cad.glb import write_glb  # noqa: E402

PACKING = 0.85


def capacity_m(w, diameter_mm):
    r = w["CoreRadius"] - w.get("WindingTaper", 0.0) / 2
    R = w["MaxWindingRadius"]
    vol = math.pi * (R * R - r * r) * w["WindingWidth"] * PACKING
    return vol / (math.pi * diameter_mm ** 2 / 4) / 1000.0


def wound_radius(w, fill):
    r = w["CoreRadius"] - w.get("WindingTaper", 0.0) / 2
    R = w["MaxWindingRadius"]
    f = min(max(fill, 0.0), 1.0)
    return math.sqrt(r * r + f * (R * R - r * r))


def profile(w, fill, n_axial=64):
    """(r, y) outline of the wound body: core underneath, the winding's top with rounded shoulders at both ends."""
    y0, y1 = w["WindingStartY"], w["WindingEndY"]
    core0, core1 = w["CoreRadius"], w["CoreRadius"] - w.get("WindingTaper", 0.0)
    rw = wound_radius(w, fill)
    depth = rw - (core0 + core1) / 2
    sh = min(1.2, max(0.15, depth * 0.45))           # shoulder radius: turns fall off towards the lips
    ys = np.linspace(y0, y1, n_axial)
    top = []
    for y in ys:
        # distance from the nearer end, shoulder as a quarter ellipse
        e = min(y - y0, y1 - y)
        drop = 0.0 if e >= sh else sh - math.sqrt(max(0.0, sh * sh - (sh - e) ** 2))
        core = core0 + (core1 - core0) * (y - y0) / (y1 - y0)
        top.append((max(core + 0.02, rw - drop), y))
    bottom = [(core0 + (core1 - core0) * (y - y0) / (y1 - y0) + 0.01, y) for y in ys[::-1]]
    return top + bottom


def revolve_mesh(prof, segments=96):
    P = np.array(prof, float)
    n = len(P)
    V = []
    for k in range(segments):
        a = 2 * math.pi * k / segments
        c, s = math.cos(a), math.sin(a)
        for r, y in P:
            V.append((r * c, y, r * s))
    V = np.array(V)
    T = []
    for k in range(segments):
        k2 = (k + 1) % segments
        for i in range(n):
            i2 = (i + 1) % n
            a, b, c_, d = k * n + i, k * n + i2, k2 * n + i, k2 * n + i2
            T.append((a, c_, b))
            T.append((b, c_, d))
    return V, np.array(T, np.uint32)


def main():
    src = sys.argv[1]
    fills = [float(f) for f in sys.argv[2:]] or [0.25, 0.5, 0.75, 1.0]
    meta = json.load(open(os.path.join(src, "parts.json")))
    w = meta["_winding"]
    line_d = meta.get("_line_diameter", 0.16)
    print("[winding] LineCapacity %.0f m of %.2f mm line (k %.2f); full radius %.2f mm, core %.2f mm" % (
        capacity_m(w, line_d), line_d, PACKING, w["MaxWindingRadius"], w["CoreRadius"]))
    for f in fills:
        if f <= 0:
            print("[winding] fill 0: no mesh (the line is invisible)")
            continue
        V, T = revolve_mesh(profile(w, f))
        name = "Line_%03d" % round(f * 100)
        n = write_glb(os.path.join(src, name + ".glb"), name, V, T)
        meta[name] = {"pivot": "SpoolPivot", "component": "line", "triangles": n, "fill": f,
                      "wound_radius_mm": round(wound_radius(w, f), 3)}
        print("[winding] %s radius %.2f mm, %d triangles" % (name, wound_radius(w, f), n))
    json.dump(meta, open(os.path.join(src, "parts.json"), "w"), indent=1)


if __name__ == "__main__":
    main()

"""Bake the nine remaining playable Fishfold fisheries using game metres.

blender --background --python tools/assets/fishery_terrain.py -- --terrain DIR --previews DIR
The layouts are authored interpretations of the atlas, with fictional bathymetry.
"""

import argparse
from array import array
from dataclasses import dataclass
from math import cos, exp, radians, sin
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bellcliff_terrain import WIDTH, HEIGHT, X_MIN, Z_MIN, ellipse, grain, hill, preview, smooth


@dataclass(frozen=True)
class Fishery:
    # Ellipses use centre X/Z, radii in metres, and optionally a heading in degrees.
    basins: tuple
    land: tuple
    # Gaussian elevation features. Use negative depth bias for shelves.
    hills: tuple
    depth: float
    shelf: float
    depth_bias: tuple
    bank: float
    sand: float
    woodland: float
    # Broad habitat patches in X/Z with their horizontal radii.
    wet: tuple = ()
    clearings: tuple = ()


FISHERIES = {
    # Windermere: two wooded bowls with a shallow saddle round the island.
    "staw": Fishery(((9,-33,35,35), (-5,-69,15,19), (-12,-106,38,42,-18)),
        ((-5,-69,5,10,-12),), ((-64,-88,38,80,12), (54,-127,34,52,9)),
        11, 18, ((-14,-115,25,27,3.2), (-4,-69,19,12,-2.7)), 2.1, .42, .72,
        ((34,-37,29,42,1),), ((40,-26,28,47,1),)),
    # Balaton: low windward peninsula, broad mudflats and small gaps in the reedbeds.
    "zatoka": Fishery(((6,-43,79,46,-8), (-28,-81,56,38), (54,-77,48,51)),
        ((-81,-52,45,13,-12),), ((-74,-108,33,48,3.2), (86,-105,30,49,5)),
        4.5, 27, ((29,-58,13,40,.85), (-38,-41,23,22,-.6)), .85, .48, .26,
        ((-49,-49,35,35,1.2), (75,-63,32,48,1.2), (35,-103,32,24,.75)),
        ((-22,-10,47,20,.9),)),
    # Rotoiti: steep wooded slopes close to the water, across a glacial trough.
    "gory": Fishery(((2,-25,24,28), (3,-84,36,67,-9), (-12,-144,35,43,6)),
        (), ((-54,-103,37,63,43), (62,-108,42,67,45), (-16,-205,46,29,49)),
        18, 15, ((5,-113,14,52,3.3),), 3.6, .76, .92,
        ((16,-14,18,19,.7),), ((-14,1,13,20,.8),)),
    # Upper Lough Erne: low drumlin islands and a side channel beneath a footbridge.
    "starorzecze": Fishery(((0,-38,64,41), (-33,-76,42,54,-15), (46,-81,48,52,16), (2,-122,26,37)),
        ((-21,-30,12,9), (-21,-6,8,8), (23,-54,16,24,-10),
         (-26,-94,14,21,-16), (54,-106,17,14), (-59,-132,27,26)),
        ((-69,-103,34,63,5), (72,-114,36,52,6)),
        4.2, 13, ((10,-130,17,25,3.1),), 1.45, .32, .41,
        ((-42,-26,43,66,1.1), (53,-84,43,57,1.1), (-9,-116,33,33,.8)),
        ((19,-52,23,37,.85), (-24,-96,31,45,.9))),
    # Lomond: wide low banks at the entrance, then a steep and narrow northern loch.
    "jezioro_brzosz": Fishery(((14,-36,75,39,-7), (14,-90,36,54,-21), (42,-145,24,53,-19)),
        ((-16,-37,14,10,-22), (33,-57,12,8,16)),
        ((-43,-126,40,55,27), (100,-120,37,58,22), (22,-204,54,20,33)),
        16, 23, ((43,-149,16,37,3.7), (9,-34,43,20,-2.9)), 2.45, .52, .72,
        ((-26,-24,40,32,1.15), (67,-44,38,30,.85)), ((43,1,24,20,.9),)),
    # Garda: limestone walls enclosing a clear basin with a fast drop beyond the gravel.
    "wyrobisko": Fishery(((0,-27,47,31), (-8,-87,45,68,-24), (27,-142,40,52,-24)),
        ((-69,-77,23,31),),
        ((-62,-87,30,76,39), (72,-115,38,64,31), (22,-195,50,34,42)),
        22, 15, ((8,-126,18,46,3.4),), 3.2, .93, .46,
        ((33,-5,18,15,.65),), ((49,-17,36,36,1), (-42,-73,20,41,.75))),
    # Inari: wind-rounded skerries, pine islands and a long clear channel on the east.
    "pojezierze": Fishery(((0,-54,67,57), (33,-107,76,66,-22), (-33,-114,54,48,15)),
        ((-45,-34,10,7,20), (-21,-66,15,10,-18), (-53,-95,7,10,30), (18,-84,11,9),
         (34,-112,17,12,22), (2,-137,6,4), (-35,-141,11,6)),
        ((-92,-86,37,78,8), (109,-147,38,53,10), (33,-111,10,8,6)),
        15, 19, ((58,-99,19,47,3), (-24,-102,36,41,-2)), 2.75, .69, .8,
        ((-46,-12,27,19,.9), (2,-146,25,24,.73)), ((-18,-69,16,11,.65),)),
    # Yellowstone: two asymmetric arms divided by a forested spur from the far shore.
    "rozlewisko": Fishery(((4,-55,88,57), (-63,-111,42,70,-15), (59,-111,53,68,16)),
        ((7,-166,28,70,-11), (-113,-78,17,35)),
        ((-111,-132,41,67,14), (6,-164,25,43,14), (98,-163,37,49,21)),
        17, 21, ((62,-118,29,34,6), (-64,-121,22,38,-2.8)), 2.9, .78, .89,
        ((-56,-28,41,32,.8), (80,-103,32,37,.86)), ((-42,-3,30,26,.9), (79,-59,25,23,.7))),
    # Minnewanka: a curving gravel shoreline, a wooded opposite slope and a deeper distant reach.
    "zapora": Fishery(((0,-28,45,31), (-22,-64,44,51,25), (5,-110,54,60,-38), (59,-146,47,44,-32)),
        ((68,-52,34,29),),
        ((-73,-106,35,78,19), (85,-93,37,56,24), (83,-184,45,29,18)),
        24, 20, ((36,-138,31,38,4.3), (-18,-59,19,21,-2.7)), 2.65, .95, .84,
        ((-34,-12,26,20,.88),), ((44,-44,35,61,.93),)),
}


def outline(x, z, shapes, blend=0.0):
    best = -1000.0
    for cx, cz, rx, rz, *heading in shapes:
        angle = radians(heading[0]) if heading else 0.0
        dx, dz = x - cx, z - cz
        edge = ellipse(dx * cos(angle) + dz * sin(angle), dz * cos(angle) - dx * sin(angle), 0, 0, rx, rz)
        # Round the joins between adjoining bays without joining separate islands.
        gap = max(0.0, blend - abs(best - edge))
        best = max(best, edge) + (gap * gap / (4.0 * blend) if gap > 0.0 else 0.0)
    return best


def patches(x, z, shapes):
    return max((hill(x, z, *shape) for shape in shapes), default=0.0)


def sampler(site, seed):
    def sample(x, z):
        land = outline(x, z, site.land)
        edge = outline(x, z, site.basins, blend=7.0)
        edge += grain(x, z, .045, seed + 3) * 3.8 + grain(x, z, .12, seed) * 1.15
        land += grain(x, z, .12, seed + 1) * 1.3
        shore = min(edge, -land)
        approach = (1 - smooth(5, 14, abs(x))) * (1 - smooth(5, 21, abs(z)))
        shore += (1 - z - shore) * approach
        wet = smooth(.19, .72, patches(x, z, site.wet) + .2 * grain(x, z, .13, seed))
        clearing = smooth(.2, .85, patches(x, z, site.clearings))
        forest = smooth(.12, .76, site.woodland - .3 + grain(x, z, .038, seed + 2) * .6
                        - clearing * .72 - wet * .25)
        sand = min(1., max(0., site.sand + grain(x, z, .072, seed + 4) * .4 - wet * .16))
        if shore > 0:
            depth = site.depth * (1 - exp(-shore / site.shelf))
            depth += sum(hill(x, z, *shape) for shape in site.depth_bias) * smooth(2, 12, shore)
            # Keep a wadeable bank and a navigable launch even beside the deepest basins.
            depth += (0.32 * shore - depth) * approach
            return -depth, shore, (forest, sand, wet)
        dry = -shore
        relief = sum(hill(x, z, *shape) for shape in site.hills)
        island = 1.5 * smooth(0, 10, land) + 1.1 * smooth(10, 21, land)
        height = site.bank * smooth(0, 14, dry) + .75 * smooth(0, 5, dry)
        rock = smooth(8, 26, relief)
        toe = 6.0 + 4.0 * grain(x, z, .067, seed + 8)
        face = smooth(0, toe + 6.0, dry)
        if rock > 0:
            # Gullies follow the high bank with tilted beds and a broken apron at the foot.
            gouge = abs(grain(x * 1.7, z * .8, .055, seed + 9))
            ledge = sin(dry * 1.08 + z * .23 + grain(x, z, .12, seed + 5) * 1.4)
            strata = 1.3 * ledge + 2.9 * grain(x, z, .18, seed + 7)
            relief += rock * (strata - 6.5 * smooth(.16, .52, gouge))
            rubble = grain(x, z, .29, seed + 1) * 0.85
            height += rock * rubble * smooth(1, 4, dry) * (1 - smooth(4, 10, dry))
        height += (relief + island + grain(x, z, .17, seed + 6) * .48) * face
        height += (1.1 * smooth(0, 6, dry) - height) * approach
        return max(0., height), shore, (forest, sand, wet)

    return sample


def bake(path, sample):
    heights, shores, habitats = array("f"), array("f"), bytearray()
    for z in range(Z_MIN, Z_MIN + HEIGHT):
        for x in range(X_MIN, X_MIN + WIDTH):
            height, shore, weights = sample(x, z)
            heights.append(height)
            shores.append(shore)
            habitats.extend(round(weight * 255) for weight in weights)
    if sys.byteorder != "little":
        heights.byteswap()
        shores.byteswap()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as stream:
        stream.write(struct.pack("<4siiiii", b"FFH2", X_MIN, Z_MIN, 1, WIDTH, HEIGHT))
        heights.tofile(stream)
        shores.tofile(stream)
        stream.write(habitats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--terrain", type=Path, required=True)
    parser.add_argument("--previews", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    for i, (name, site) in enumerate(FISHERIES.items(), start=2):
        sample = sampler(site, i * 1.37)
        bake(args.terrain / name / "surface.ffh", sample)
        if args.previews:
            preview(args.previews / (name + ".blend"), sample, title=name, markers=(("Start", 0, 4.5),))
        print(f"Finished {name}", flush=True)

"""Bake the Bellcliff prototype and save an editable terrain preview in Blender.

blender --background --python tools/assets/bellcliff_terrain.py -- --out <directory> --blend <path>
Mesh coordinates in Blender are X east, Y towards the lake, Z up. The raster is in Unity X/Z and metres.
"""

import argparse
from array import array
from math import exp, hypot, sin
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector, noise


X_MIN, Z_MIN = -225, -255
WIDTH, HEIGHT = 451, 391


def smooth(start, end, value):
    t = min(1.0, max(0.0, (value - start) / (end - start)))
    return t * t * (3.0 - 2.0 * t)


def ellipse(x, z, cx, cz, rx, rz):
    """Positive inside, with edge slope close to one in world metres."""
    u, v = (x - cx) / rx, (z - cz) / rz
    radius = hypot(u, v)
    if radius < 0.001:
        return min(rx, rz)
    edge_scale = radius / hypot(u / rx, v / rz)
    return (1.0 - radius) * edge_scale


def grain(x, z, frequency, offset=0.0):
    return noise.noise(Vector((x * frequency, z * frequency, offset)), noise_basis="PERLIN_ORIGINAL")


def hill(x, z, cx, cz, rx, rz, height):
    return height * exp(-((x - cx) / rx) ** 2 - ((z - cz) / rz) ** 2)


def sample(x, z):
    main = ellipse(x, z, 0, -60, 76, 62)
    inlet = ellipse(x, z, 22, -83, 66, 35)
    cape = ellipse(x, z, -88, -72, 32, 36)
    island = ellipse(x, z, 12, -55, 13, 9)
    irregularity = grain(x, z, 0.058, 2.3) * 1.8 * smooth(9, 24, abs(x))
    shore = min(max(main, inlet) + irregularity, -cape, -island)
    if shore > 0.0:
        # The shallow inlet, the channel round the island, and a deeper trench towards the cliff.
        depth = 7.7 * (1.0 - exp(-shore / 18.0)) * (0.55 + 0.45 * smooth(9, 23, shore))
        depth += hill(x, z, -32, -75, 19, 28, 4.1) * smooth(3, 14, shore)
        depth -= hill(x, z, 19, -17, 17, 13, 0.65) * smooth(2, 8, shore)
        return -depth, shore

    dry = -shore
    bank = 0.8 * smooth(0, 5, dry) + 1.6 * smooth(5, 28, dry)
    if island > 0.0:
        crown = 2.1 * smooth(0.0, 6.0, island)
        return bank + crown, shore

    cliff = hill(x, z, -79, -73, 27, 31, 20) * smooth(0, 9, dry)
    # Broken strata and vertical ribs read as a rock face from the far side of the bay.
    relief = grain(x, z, 0.33, 9.8) * 2.6 + sin(z * 0.78 + x * 0.37) * 0.85
    cliff += relief * smooth(1, 7, dry) * smooth(3, 14, cliff) * (1 - smooth(12, 23, dry))
    back = (
        hill(x, z, -79, -177, 63, 64, 34)
        + hill(x, z, 23, -193, 54, 56, 42)
        + hill(x, z, 99, -152, 50, 54, 24)
        + hill(x, z, -32, -224, 38, 29, 22)
    ) * smooth(6, 52, dry)
    surface = grain(x, z, 0.095, 5.2) * 0.7 * smooth(0, 10, dry)
    return max(0.0, bank + cliff + back + surface), shore


def bake(path):
    heights, shores = array("f"), array("f")
    for zi in range(HEIGHT):
        for xi in range(WIDTH):
            height, shore = sample(X_MIN + xi, Z_MIN + zi)
            heights.append(height)
            shores.append(shore)
    if sys.byteorder != "little":
        heights.byteswap()
        shores.byteswap()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as stream:
        stream.write(struct.pack("<4siiiii", b"FFH1", X_MIN, Z_MIN, 1, WIDTH, HEIGHT))
        heights.tofile(stream)
        shores.tofile(stream)


def preview(path, sampler=sample, title="Bellcliff", markers=(("Chapel", 12, -55), ("Tower", -70, -73), ("Player start", 0, 4.5))):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    xs = range(X_MIN, X_MIN + WIDTH, 2)
    zs = range(Z_MIN, Z_MIN + HEIGHT, 2)
    points = [(x, -z, sampler(x, z)[0]) for z in zs for x in xs]
    faces = []
    for row in range(len(zs) - 1):
        for col in range(len(xs) - 1):
            p = row * len(xs) + col
            faces.append((p, p + len(xs), p + len(xs) + 1, p + 1))
    mesh = bpy.data.meshes.new(title + " terrain")
    mesh.from_pydata(points, [], faces)
    mesh.update()
    land = bpy.data.objects.new(title + " terrain and lake bed", mesh)
    bpy.context.collection.objects.link(land)
    for name, rgb in (("Land", (.24, .3, .17)), ("Lake bed", (.05, .19, .25)), ("Limestone", (.5, .48, .42))):
        material = bpy.data.materials.new(name)
        material.diffuse_color = (*rgb, 1)
        mesh.materials.append(material)
    for face in mesh.polygons:
        face.material_index = 1 if face.center.z < 0 else 2 if face.normal.z < 0.65 else 0
    for name, x, z in markers:
        mark = bpy.data.objects.new(name, None)
        mark.empty_display_size = 4
        mark.location = (x, -z, sampler(x, z)[0])
        bpy.context.collection.objects.link(mark)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.shading.color_type = "MATERIAL"
            view = area.spaces.active.region_3d
            view.view_location = (0, 65, 0)
            view.view_distance = 235
            view.view_rotation = Vector((0.28, 0.62, -1.0)).to_track_quat('-Z', 'Y')
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--blend", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    bake(args.out)
    if args.blend:
        preview(args.blend)

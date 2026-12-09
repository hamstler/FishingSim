"""Product photo studio in Cycles: a light rig that follows the camera (key, fill, rim and a top strip that the
metal reflects), a neutral graded backdrop, and a list of standard views plus close-ups."""
import math
import os

import bpy
from mathutils import Vector

from .geo import MM


def setup_render(samples=192, res=(1600, 1200)):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == kind]
                if gpus:
                    for d in prefs.devices:
                        d.use = d.type == kind
                    sc.cycles.device = 'GPU'
                    print("[studio] device", kind, [d.name for d in gpus])
                    break
            except TypeError:
                continue
    except Exception as e:  # the CPU is a fine fallback
        print("[studio] GPU setup failed:", e)
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    sc.cycles.max_bounces = 12
    sc.cycles.glossy_bounces = 6
    sc.cycles.transparent_max_bounces = 8
    # world: a soft studio gradient (bright above, dark below) seen in reflections; the camera sees mid grey
    w = bpy.data.worlds.new("Studio")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputWorld')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.02, 0.022, 0.025, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.9, 0.92, 0.95, 1)
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    light_bg = nt.nodes.new('ShaderNodeBackground')
    light_bg.inputs['Strength'].default_value = 0.6
    nt.links.new(ramp.outputs['Color'], light_bg.inputs['Color'])
    cam_bg = nt.nodes.new('ShaderNodeBackground')
    cam_bg.inputs['Color'].default_value = (0.16, 0.165, 0.17, 1)
    cam_bg.inputs['Strength'].default_value = 1.0
    lp = nt.nodes.new('ShaderNodeLightPath')
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac'])
    nt.links.new(light_bg.outputs[0], mix.inputs[1])
    nt.links.new(cam_bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])


def _area(name, size, power, shape='RECTANGLE', size_y=None):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.shape = shape
    ld.size = size
    if size_y is not None:
        ld.size_y = size_y
    ld.energy = power
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.visible_camera = False
    return ob


class Studio:
    def __init__(self):
        self.cam_data = bpy.data.cameras.new("Cam")
        self.cam_data.sensor_width = 36.0
        self.cam = bpy.data.objects.new("Cam", self.cam_data)
        bpy.context.scene.collection.objects.link(self.cam)
        bpy.context.scene.camera = self.cam
        self.key = _area("Key", 0.32, 40.0)
        self.fill = _area("Fill", 0.5, 14.0)
        self.rim = _area("Rim", 0.25, 30.0)
        self.strip = _area("Strip", 0.7, 22.0, 'RECTANGLE', 0.08)
        # watts at k = 0.4 m (scaled with the square of the distance): ~1 W/m2 on the key side
        self.power = [4.0, 1.3, 3.0, 2.2]

    def aim(self, ob, pos, target, roll_up=Vector((0, 0, 1))):
        ob.location = pos
        d = (target - pos).normalized()
        ob.rotation_euler = d.to_track_quat('-Z', 'Y' if abs(d.dot(roll_up)) < 0.99 else 'X').to_euler()
        if abs(d.dot(roll_up)) < 0.99:
            # keep the world's up as the picture's up
            right = d.cross(roll_up).normalized()
            up = right.cross(d)
            from mathutils import Matrix
            m = Matrix((right, up, -d)).transposed()
            ob.rotation_euler = m.to_euler()

    def shoot(self, path, target_mm, direction, dist_m, lens=85.0, up=(0, 0, 1)):
        tgt = Vector(target_mm) * MM
        d = Vector(direction).normalized()
        upv = Vector(up)
        pos = tgt + d * dist_m
        self.cam_data.lens = lens
        self.cam_data.clip_start = 0.002
        self.cam_data.clip_end = 20.0
        self.aim(self.cam, pos, tgt, upv)
        f = -d
        right = f.cross(upv)
        if right.length < 1e-6:
            right = Vector((1, 0, 0))
        right.normalize()
        u = right.cross(f).normalized()
        k = max(0.25, dist_m * 1.6)
        self.aim(self.key, tgt - f * k + right * k * 0.8 + u * k * 0.9, tgt, upv)
        self.aim(self.fill, tgt - f * k - right * k * 1.1 + u * k * 0.1, tgt, upv)
        self.aim(self.rim, tgt + f * k * 0.9 - right * k * 0.3 + u * k * 0.8, tgt, upv)
        self.aim(self.strip, tgt + u * k * 1.3 - f * k * 0.2, tgt, f)
        s = (k / 0.4) ** 2
        self.key.data.energy = self.power[0] * s
        self.fill.data.energy = self.power[1] * s
        self.rim.data.energy = self.power[2] * s
        self.strip.data.energy = self.power[3] * s
        sc = bpy.context.scene
        sc.render.filepath = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.render.render(write_still=True)
        print("[studio] wrote", path)


def frame_distance(radius_m, lens=85.0, sensor=36.0, aspect=0.75, margin=1.12):
    half = math.atan((sensor * aspect / 2.0) / lens)
    return radius_m * margin / math.sin(half)

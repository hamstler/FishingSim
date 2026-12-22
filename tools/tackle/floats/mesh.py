"""Background Blender stage. Revolve FreeCAD samples, keeping Z=0 at the waterline."""
import bpy, json, sys, math
from math import sin, cos, pi
from pathlib import Path
from mathutils import Vector
root=Path(sys.argv[sys.argv.index('--')+1])
rows=json.loads((root/'cad.json').read_text(encoding='utf8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
def material(name,color,metal=0,rough=.27):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(*color,1)
    shader.inputs['Metallic'].default_value=metal
    shader.inputs['Roughness'].default_value=rough
    return mat
carbon=material('Carbon',(.009,.013,.018),.28)
brass=material('Brass',(.88,.49,.13),.79)
steel=material('Steel',(.43,.51,.57),.88)
ivory=material('Ivory',(.91,.88,.72))
paints=[material('Lacquer '+str(i),c,.18) for i,c in enumerate([
    (.016,.137,.129),(.052,.085,.20),(.36,.043,.018),(.175,.21,.043),(.32,.132,.042)])]
tips=[material('Signal '+str(i),c) for i,c in enumerate([(1,.044,.002),(.72,1,.005),(1,.29,.003)])]

def build(row):
    verts,faces,slots=[],[],[]
    mats=[carbon,brass,steel,ivory,paints[row['palette']],tips[row['signal']]]
    def circle(coords):
        ids=[]
        for v in coords:
            ids.append(len(verts))
            verts.append(tuple(x*.001 for x in v))
        return ids
    def connect(a,b,idx):
        for i in range(len(a)):
            faces.append((a[i-1],a[i],b[i],b[i-1]))
            slots.append(idx)
    h,k,a,r,s=(row[key] for key in ('body_mm','keel_mm','antenna_mm','antenna_r','keel_r'))
    rings=[(s,-h-k,0),(s,-h-.85*k,2 if row['mount']!='fixed' else 0),(s,-h-.08*k,0),(s,-h,1)]
    for i,(radius,z) in enumerate(row['profile'][1:],1):
        col=1 if i in (6,23,26) else (0 if i<6 or i>26 else (3 if i in (24,25) else 4))
        rings.append((radius,z,col))
    rings.append((r,a*.10,0))
    for j in range(row['bands']):
        end=.10+.58*(j+1)/row['bands']
        rings.extend([(r,a*(end-.058),3 if j%2==0 else 5),(r,a*end,0)])
    rings.append((r,a-r,5))
    for j in range(1,5):
        rings.append((r*cos(j*pi/10),a-r+r*sin(j*pi/10),5))
    last=None
    for radius,z,col in rings:
        ids=circle((radius*cos(i*pi/16),radius*sin(i*pi/16),z) for i in range(32))
        if last is None:
            faces.append(tuple(reversed(ids))); slots.append(0)
        else: connect(last,ids,col)
        last=ids
    tip=circle([(0,0,a)])[0]
    for i in range(32):
        faces.append((last[i-1],last[i],tip)); slots.append(5)
    for x,z,R,t in row['eyes']:
        loops=[]
        for j in range(24):
            u=j*pi/12
            loops.append(circle((x+(R+t*cos(v))*cos(u),t*sin(v),z+(R+t*cos(v))*sin(u))
                                for v in (i*pi/4 for i in range(8))))
        for j in range(24): connect(loops[j-1],loops[j],2)
    mesh=bpy.data.meshes.new(row['id'])
    mesh.from_pydata(verts,[],faces)
    if mesh.validate(): raise ValueError(row['id'])
    for mat in mats: mesh.materials.append(mat)
    for face,slot in zip(mesh.polygons,slots):
        face.material_index=slot
        face.use_smooth=len(face.vertices)<=4
    obj=bpy.data.objects.new(row['id'],mesh)
    scene.collection.objects.link(obj)
    for key in ('mass_g','shot_g','purpose','method','mount'): obj[key]=row[key]
    return obj

objects=[]
for row in rows:
    obj=build(row)
    objects.append(obj)
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    result=bpy.ops.export_scene.gltf(filepath=str(root/(row['id']+'.glb')),export_format='GLB',
        use_selection=True,export_extras=True,export_yup=True,export_animations=False)
    if 'FINISHED' not in result: raise RuntimeError(row['id'])
    obj.select_set(False)
# Editable collection. Leave each object's origin at its own waterline.
for i,obj in enumerate(objects):
    obj.location=((i%10)*.075,0,-(i//10)*.38)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'floats.blend'),compress=True)
if '--preview' in sys.argv:
    sample=[i for i in range(len(rows)) if i%10==min(5,len(rows)-1)][:20]
    for i,obj in enumerate(objects):
        obj.hide_render=i not in sample
    for j,i in enumerate(sample):
        obj=objects[i]
        scale=.87/obj.dimensions.z
        obj.scale=(scale,)*3
        obj.location=((j%10-4.5)*.31,0,.53-(j//10)*1.06+ .435-rows[i]['antenna_mm']*.001*scale)
    bpy.ops.object.camera_add(location=(0,-6,0),rotation=(pi/2,0,0))
    scene.camera=bpy.context.object
    scene.camera.data.type='ORTHO'
    scene.camera.data.ortho_scale=3.2
    scene.world=bpy.data.worlds.new('Studio')
    scene.world.color=(.10,.14,.18)
    for loc,power,width in [((-2,-3,3),340,2),((3,-2,1),170,2),((0,2,2),380,3)]:
        bpy.ops.object.light_add(type='AREA',location=loc)
        light=bpy.context.object
        light.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
        light.data.energy=power
        light.data.size=width
    scene.render.engine='CYCLES'
    scene.cycles.samples=6
    scene.cycles.use_denoising=True
    scene.render.resolution_x=1800
    scene.render.resolution_y=1200
    scene.render.resolution_percentage=100
    scene.render.filepath=str(root/'preview.png')
    bpy.ops.render.render(write_still=True)

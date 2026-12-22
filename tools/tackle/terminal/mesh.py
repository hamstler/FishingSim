"""Background Blender worker. Build metre-scale meshes from the same sections as FreeCAD."""
import bpy,sys,json,zipfile,math,tempfile
from pathlib import Path
from math import sin,cos,pi
from mathutils import Vector
root=Path(sys.argv[sys.argv.index('--')+1])
rows=json.loads((root/'cad.json').read_text(encoding='utf8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
palette=[(.06,.42,.45),(.32,.43,.09),(.06,.18,.45),(.51,.21,.03),(.93,.45,.04),
         (.58,.06,.02),(.25,.36,.19),(.56,.67,.72),(.31,.38,.43),(.12,.29,.26)]
cache={}
def material(tag,f):
    colors={'metal':(.48,.54,.56),'wire':(.11,.145,.12),'dark':(.03,.04,.055),'ink':(.012,.017,.025),
            'accent':palette[f],'thread':tuple(c*.82+.10 for c in palette[f]),
            'weight':[(.21,.23,.26),(.41,.44,.47),(.59,.36,.10),(.12,.14,.15),(.39,.43,.46)][f%5]}
    color=colors[tag]
    if (tag,color) in cache: return cache[tag,color]
    m=bpy.data.materials.new(tag+'_'+str(f))
    m.use_nodes=True
    shader=m.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(*color,1)
    shader.inputs['Metallic'].default_value=.73 if tag in ('metal','wire','weight') else .09
    shader.inputs['Roughness'].default_value=.36 if tag!='thread' else .23
    cache[tag,color]=m
    return m

def build(row):
    verts,faces,slots,mats,flat=[],[],[],[],[]
    def circle(coords):
        start=len(verts)
        verts.extend((x*.001,y*.001,z*.001) for x,y,z in coords)
        return range(start,len(verts))
    def face(indices,smooth=True):
        faces.append(indices);slots.append(slot);flat.append(not smooth)
    def join(a,b,smooth=True):
        for i in range(len(a)): face((a[i-1],a[i],b[i],b[i-1]),smooth)
    for kind,tag,*data in row['parts']:
        f=(int(row['id'][-1])-1)%5 if tag=='weight' and row['category']=='sinkers' else (0 if tag=='weight' else row['finish'])
        m=material(tag,f)
        if m not in mats: mats.append(m)
        slot=mats.index(m)
        if kind=='lathe':
            p=data[0]
            ls=[circle((r*cos(i*pi/20),r*sin(i*pi/20),z) for i in range(40)) for r,z in p]
            for i,b in enumerate(ls):
                join(ls[i-1],b,abs(p[i][1]-p[i-1][1])>1e-7)
        elif kind=='box':
            x,y,z,w,d,h,a=data
            lo,hi=[circle((x+u*w*cos(a)-v*d*sin(a),y+u*w*sin(a)+v*d*cos(a),z+dz)
                   for u,v in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]) for dz in (-h/2,h/2)]
            join(lo,hi,False);face(tuple(reversed(lo)),False);face(tuple(hi),False)
        else:
            if kind=='coil':
                R,w,h,ang,t=data
                x=y=0;z=-h/2;start=.16;steps=48*t;vertical=False
            else:
                start=h=0;ang=2*pi;steps=32;vertical=False
                if kind=='loop':
                    R,w,z,x,y=data;x+=R
                else:
                    R,w,z,x,vertical=data;y=0
            ls=[]
            for j in range(steps+int(kind=='coil')):
                u=start+ang*j/steps
                def point(v):
                    rad=R+w*cos(v)
                    A=rad*cos(u);B=rad*sin(u);C=w*sin(v)
                    if vertical: return x+A,-C,z+B
                    return x+A,y+B,z+C+h*j/steps
                ls.append(circle(point(i*pi/4) for i in range(8)))
            for j in range(1,len(ls)): join(ls[j],ls[j-1])
            if kind=='coil':
                face(tuple(ls[0]),False);face(tuple(reversed(ls[-1])),False)
            else: join(ls[0],ls[-1])
    mesh=bpy.data.meshes.new(row['id'])
    mesh.from_pydata(verts,[],faces)
    if mesh.validate(): raise ValueError(row['id'])
    for m in mats: mesh.materials.append(m)
    for poly,slot,isflat in zip(mesh.polygons,slots,flat):
        poly.material_index=slot
        poly.use_smooth=not isflat
    obj=bpy.data.objects.new(row['id'],mesh)
    for k,v in row.items():
        if isinstance(v,(str,float,int)): obj[k]=v
    return obj

objects=[]
with tempfile.TemporaryDirectory(dir=root) as tmp, zipfile.ZipFile(root/'glb.zip','w',zipfile.ZIP_DEFLATED,compresslevel=2) as out:
    for i,row in enumerate(rows):
        obj=build(row)
        objects.append(obj)
        scene.collection.objects.link(obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active=obj
        path=Path(tmp)/(row['id']+'.glb')
        status=bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,
            export_extras=True,export_yup=True,export_animations=False)
        if 'FINISHED' not in status: raise RuntimeError(row['id'])
        out.write(path,path.name)
        path.unlink()
        scene.collection.objects.unlink(obj)
        if i%100==99: print('GLB',row['id'],flush=True)
for i,obj in enumerate(objects):
    scene.collection.objects.link(obj)
    obj.location=((i%25)*.16,(i//25)*.16,0)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'models.blend'),compress=True)
# Ten family samples in an independent studio view, equal framing for readability.
sample=[min(len(objects)-1,i+55) for i in range(0,len(objects),100)]
for i,obj in enumerate(objects): obj.hide_render=i not in sample
for j,i in enumerate(sample):
    obj=objects[i]
    scale=.78/max(obj.dimensions)
    obj.scale=(scale,)*3
    obj.rotation_euler=(.88 if root.name in ('lines','leaders') else .32,0,-.55)
    obj.location=(j%5-2,0,.53-(j//5)*1.06)
bpy.ops.object.camera_add(location=(0,-7,0),rotation=(pi/2,0,0))
scene.camera=bpy.context.object
scene.camera.data.type='ORTHO'
scene.camera.data.ortho_scale=5.1
scene.world=bpy.data.worlds.new('Studio')
scene.world.color=(.20,.24,.28)
for loc,power,width in [((-2,-3,3),430,2),((3,-2,1),220,2),((0,2,2),510,3)]:
    bpy.ops.object.light_add(type='AREA',location=loc)
    light=bpy.context.object
    light.rotation_euler=(-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    light.data.energy=power
    light.data.size=width
scene.render.engine='CYCLES'
scene.cycles.samples=6
scene.cycles.use_denoising=True
scene.render.resolution_x=1800
scene.render.resolution_y=760
scene.render.resolution_percentage=100
scene.render.filepath=str(root/'preview.png')
bpy.ops.render.render(write_still=True)

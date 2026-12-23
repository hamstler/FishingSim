"""Fishfold smokehouse, metres. Front faces -Y (Unity +Z). Blender -b -P smokehouse.py -- output-dir"""
import bpy, math, sys, random
from math import pi, atan2, cos, sin, hypot
from mathutils import Vector, Euler
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import building_surface
out=Path(sys.argv[sys.argv.index('--')+1])
rng=random.Random(274)
bpy.ops.wm.read_factory_settings(use_empty=True)
palette={'Cedar':(.34,.18,.085),'Oak':(.21,.105,.05),'Honey':(.5,.3,.13),'Stone':(.31,.28,.23),
         'Slate':(.12,.14,.15),'Iron':(.05,.05,.045),'Soot':(.024,.017,.012),'Copper':(.46,.19,.06)}
mats=[]
for name,color in palette.items():
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    shader=m.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(*color,1)
    shader.inputs['Roughness'].default_value=.79 if name not in ('Iron','Copper') else .49
    shader.inputs['Metallic'].default_value=.62 if name in ('Iron','Copper') else 0
    mats.append(m)
def build(far):
    verts=[];faces=[];slots=[];tex=[];ends=[]
    def box(mat,at,dim,rot=(0,0,0),grain=None):
        center=Vector(at);turn=Euler(rot).to_matrix()
        local=[Vector((x*dim[0]/2,y*dim[1]/2,z*dim[2]/2)) for z in (-1,1) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
        base=len(verts)
        verts.extend(tuple(center+turn@p) for p in local)
        off=rng.random()*1.8
        stripe=rng.randrange(13)*1.8/13
        for axis,quad in [(2,(3,2,1,0)),(2,(4,5,6,7)),(1,(0,1,5,4)),(0,(1,2,6,5)),(1,(2,3,7,6)),(0,(3,0,4,7))]:
            faces.append(tuple(base+j for j in quad));slots.append(list(palette).index(mat))
            coords,end=building_surface.surface(mat,axis,quad,local,dim,center,off,stripe,grain)
            tex.extend(coords)
            ends.append(end)

    # Continuous backing behind the cladding and an inset stone plinth.
    box('Stone',(0,0,.19),(3.54,3.37,.38))
    box('Soot',(0,0,1.51),(3.36,3.19,2.4))
    for sign in (-1,1):
        for i in range(20):
            x=(i-9.5)*.17
            high=2.69+(1.70-abs(x))*.74
            box('Cedar' if i%7 else 'Honey',(x,sign*1.615,(high+.33)/2),(.166,.063,high-.33))
        for i in range(19):
            box('Cedar',(sign*1.705,(i-9)*.17,1.50),(.065,.166,2.34))
        for z in (.37,2.63):
            box('Oak',(0,sign*1.67,z),(3.66,.15,.16))
            box('Oak',(sign*1.75,0,z),(.15,3.34,.16))
        for y in (-1.64,1.64):
            box('Oak',(sign*1.71,y,1.52),(.18,.19,2.35))
            box('Oak',(sign*1.4,y*1.061,2.36),(.125,.093,.78),(0,-sign*.79,0))
        # Roof plane, lapped slate courses, eaves and gable fascia.
        slope=math.atan(.74);run=2.08;length=run/cos(slope)
        box('Oak',(sign*run/2,0,3.99-run*.37),(length+.05,3.91,.115),(0,sign*slope,0))
        box('Slate',(sign*run/2,0,4.07-run*.37),(length+.04,3.99,.062),(0,sign*slope,0))
        if not far:
            for j in range(13):
                x=(j+.53)*run/13
                box('Slate',(sign*x,0,4.119-.74*x),(.219,4.01,.036),(0,sign*(slope-.065),0))
        for y in (-2.016,2.016):
            box('Oak',(sign*run/2,y,4.015-run*.37),(length+.15,.085,.20),(0,sign*slope,0))
            box('Honey',(sign*run/2,y*1.014,4.13-run*.37),(length+.17,.075,.05),(0,sign*slope,0))
        box('Oak',(sign*2.045,0,2.435),(.12,4,.16))
        # Vented gable and framed door.
        box('Oak',(sign*.62,-1.695,1.40),(.135,.16,2.17))
        box('Oak',(sign*.79,-1.68,3.05),(1.2,.091,.099),(0,sign*.55,0))
    box('Iron',(0,0,4.13),(.19,4.16,.14))
    for y in (-2.068,2.068):
        box('Oak',(0,y,3.994),(.20,.08,.28))
        box('Copper',(0,y*1.022,4.01),(.052,.024,.052),(0,pi/4,0))
    box('Soot',(0,-1.665,3.12),(.79,.07,.5))
    for j in range(5):box('Oak',(0,-1.72,2.915+.1*j),(.83,.095,.056),(.45,0,0))
    box('Oak',(0,-1.695,2.505),(1.49,.18,.145))
    box('Soot',(0,-1.676,1.4),(1.15,.082,2.08))
    for i in range(7):box('Honey',((i-3)*.153,-1.738,1.39),(.149,.055,2.015))
    for z in (.63,2.125):
        box('Cedar',(0,-1.79,z),(1.09,.07,.152))
        box('Iron',(-.259,-1.835,z),(.80,.035,.068))
        box('Iron',(-.618,-1.83,z),(.135,.055,.18))
        if not far:
            for x in (-.62,-.43,-.22,.095):box('Copper',(x,-1.859,z),(.029,.019,.029),(0,.785,0))
    box('Cedar',(0,-1.79,1.38),(.126,.075,1.64),(0,.58,0))
    box('Iron',(.413,-1.813,1.424),(.096,.048,.29))
    box('Copper',(.413,-1.87,1.425),(.04,.053,.213))
    for z in (1.33,1.52):box('Iron',(.413,-1.842,z),(.052,.09,.04))
    for j in range(2):box('Stone',(0,-1.92-.296*j,.152-.08*j),(1.66+.23*j,.44,.30-.16*j))
    if not far:
        for sign in (-1,1):
            for j in range(10):
                for z in (.54,2.49):
                    box('Iron',((j-4.5)*.34,sign*1.651,z),(.021,.017,.021),(0,.785,0))
            for z in (.39,2.63):
                box('Iron',(sign*1.69,-1.756,z),(.047,.036,.047),(0,.785,0))
    # Masonry smoke flue with projecting cap and four open vents.
    box('Stone',(.82,.61,3.82),(.51,.52,1.69))
    box('Slate',(.82,.61,4.64),(.65,.66,.104))
    for x in (.608,1.032):
        for y in (.402,.818):box('Stone',(x,y,4.79),(.091,.091,.23))
    box('Iron',(.82,.61,4.933),(.709,.71,.077))
    me=bpy.data.meshes.new('Smokehouse')
    me.from_pydata(verts,[],faces)
    for m in mats: me.materials.append(m)
    for face,slot in zip(me.polygons,slots): face.material_index=slot
    if not far:
        building_surface.bake(me,faces,verts,ends,mats)
    uv=me.uv_layers.new(name='SurfaceMetres')
    for loop,val in zip(uv.data,tex):loop.uv=val
    obj=bpy.data.objects.new('Smokehouse',me)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    if not far:
        bevel=obj.modifiers.new('Hand eased edges','BEVEL')
        bevel.width=.006;bevel.segments=2;bevel.harden_normals=True
        bevel.use_clamp_overlap=True
        bpy.ops.object.modifier_apply(modifier=bevel.name)
    mesh=obj.data
    assert not mesh.validate()
    mesh.calc_loop_triangles()
    print('triangles',len(mesh.loop_triangles),'size',list(obj.dimensions))
    dest=out/('buildings_lod' if far else 'buildings')
    dest.mkdir(parents=True,exist_ok=True)
    if not far:bpy.ops.wm.save_as_mainfile(filepath=str(out/'smokehouse.blend'))
    bpy.ops.export_scene.gltf(filepath=str(dest/'wedzarnia_deski.glb'),use_selection=True,export_vertex_color="ACTIVE",export_all_vertex_colors=False,export_yup=True,export_animations=False)
    bpy.data.objects.remove(obj,do_unlink=True)
build(False)
build(True)

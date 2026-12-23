"""Fishfold village_build, metres. Front faces -Y (Unity +Z). Blender -b -P village_build.py -- output-dir"""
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
palette.update(Red=(.35,.055,.028),Blue=(.056,.13,.17),Green=(.055,.16,.098),Lime=(.69,.61,.45),Glass=(.032,.065,.081),Plaster=(.63,.53,.42),Distance=(1,1,1))
mats=[]
for name,color in palette.items():
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    shader=m.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(*color,1)
    shader.inputs['Roughness'].default_value=.79 if name not in ('Iron','Copper') else .49
    shader.inputs['Metallic'].default_value=.62 if name in ('Iron','Copper') else 0
    if name=='Glass':
        shader.inputs['Roughness'].default_value=.21
        shader.inputs['Base Color'].default_value=(.024,.041,.046,1)
    mats.append(m)
def build(i,name,spec,far):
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

# Each span is dimensioned in metres before Village.Fit.
    w,d,h,rise,wall=spec
    a,b=w/2,d/2
    stall=i<4 or i==5
    well=i==13
    tall=i in (4,6,8)
    gate=i in (10,12)
    trim='Lime' if i in (2,8,12) else 'Oak'
    paint=['Green','Red','Blue','Green','Blue','Green','Green','Red','Blue','Green','Red','Cedar','Blue','Honey'][i]
    def beam(mat,p,q,size):
        v=Vector(q)-Vector(p)
        box(mat,(Vector(p)+Vector(q))/2,(size,size,v.length),v.to_track_quat('Z','Y').to_euler())
    def window(x,y,z,side=0,width=1.28,height=1.35,back=False):
        def part(m,u,v,t,l,k,dep):
            box(m,(x+u,y+t if back else y-t,z+v) if not side else (x+side*t,y+u,z+v),
                (l,dep,k) if not side else (dep,l,k))
        part('Glass',0,0,.046,width,height,.074)
        if far:return
        for s in (-1,1):
            part('Honey',s*width/2,0,.125,.095,height+.1,.102)
            part(trim,0,s*height/2,.132,width+.29,.11,.17)
            if not side and not stall and z<3:
                part(paint,s*(width/2+.24),0,.085,.34,height,.09)
                for k in (-1,1):part('Oak',s*(width/2+.24),k*.41,.14,.35,.066,.052)
        part('Lime',0,0,.127,.046,height,.068)
        for t in (-1,1):
            part('Lime',0,t*height*.166,.124,width,.04,.05)
        part(trim,0,-height*.5-.071,.136,width+.36,.075,.29)
        for sidePin in (-1,1):
            part('Iron',sidePin*(width*.5-.05),height*.5,.221,.039,.039,.025)
        part('Iron',0,-height*.5-.039,.251,width+.34,.017,.087)
    if well:
        for j in range(12):
            t=j*pi/6
            for z,m,s in ((.42,'Stone',.8),(.88,'Honey',.84)):
                box(m,(s*cos(t),s*sin(t),z),(.24,.54*s,.84 if z<.5 else .12),(0,0,t))
        box('Soot',(0,0,.24),(1.2,1.2,.22))
        for s in (-1,1):box('Oak',(s*.83,0,1.79),(.15,.16,2.24))
        box('Honey',(0,0,1.79),(2.28,.14,.14))
        box('Iron',(1.12,0,1.61),(.06,.08,.42))
        box('Oak',(1.25,0,1.42),(.32,.08,.08))
        box('Copper',(0,0,1),(.029,.029,1.52))
    elif stall:
        box('Stone',(0,0,.095),(w,d,.19))
        box(wall,(0,b-.1,h*.49),(w,.14,h*.95))
        for s in (-1,1):
            for y in (-b+.1,b-.1):
                box('Oak',(s*(a-.1),y,h/2),(.19,.2,h))
                beam('Honey',(s*(a-.1),y,h-.89),(s*(a-.98),y,h-.09),.13)
            box(wall,(s*(a-.09),0,.62),(.14,d,.9))
            box(trim,(s*(a-.09),0,1.1),(.23,d,.1))
            if i!=5:box('Honey',(0,b-.44,1.7+s*.37),(w-.39,.58,.07))
        if i==5:
            box('Honey',(0,b-.47,.65),(w-.32,.6,.11))
            for s in (-1,1):box('Oak',(s*(a-.48),b-.47,.4),(.16,.44,.47))
        else:
            box(paint,(0,-b,.64),(w-.28,.14,.92))
            box('Honey',(0,-b,1.13),(w+.12,.69,.113))
            if not far:
                if i==0:
                    # Rods on two wall racks, handles on the lower shelf.
                    for side in (-1,1):
                        for j in range(7):
                            x=side*(1.18+j*.32)
                            beam('Iron',(x,b-.81,.26),(x+side*.37,b-.81,2.95),.038)
                            beam('Honey',(x,b-.81,.26),(x+side*.084,b-.81,.87),.078)
                            box('Copper',(x+.12,b-.81,.87),(.105,.18,.13))
                        box('Oak',(side*2.35,b-.87,1.56),(2.81,.087,.11))
                for j in range(int(w/.24)):
                    box('Oak',(-a+.22+j*.24,-b-.093,.64),(.036,.054,.86))
                for j in range(int(w)-1):
                    x=j-(int(w)-2)/2
                    for y in (-b,b-.43):
                        z=1.28 if y<0 else 1.49
                        box('Cedar',(x,y,z),(.83,.45,.18))
                        for s in (-1,1):box('Honey',(x,y+s*.23,z+.09),(.86,.045,.086))
            if i in (1,3):
                for edge in (-1,1):
                    x=edge*(a-.087)
                    beam('Oak',(x,-b,h-1.11),(x,-b-1.25,h-.78),.079)
                box('Oak',(0,-b-1.235,h-.78),(w,.079,.08))
                for j in range(15):
                    x=(j-7)*w/15
                    m=paint if j%2 else 'Lime'
                    box(m,(x,-b-.62,h-.51),(w/15,1.48,.06),(.28,0,0))
                    box(m,(x,-b-1.31,h-.83),(w/15,.057,.25))
    else:
        box('Stone',(0,0,.19),(w+.14,d+.14,.38))
        box(wall,(0,0,(h+.32)/2),(w,d,h-.32))
        if not far and wall in ('Cedar','Red','Blue'):
            for s in (-1,1):
                if i==7:
                    for j in range(13):
                        z=.455+j*.228
                        box('Honey',(0,s*b,z),(w+.42,.16,.218))
                        box('Cedar',(s*a,0,z),(.16,d+.38,.218))
                else:
                    for j in range(int(w/.21)):
                        box(wall,(-a+.105+j*.21,s*b,(h+.34)/2),(.204,.067,h-.34))
                    for j in range(int(d/.21)):
                        box(wall,(s*a,-b+.105+j*.21,(h+.34)/2),(.067,.204,h-.34))
        for s in (-1,1):
            for y in (-b,b):
                box(trim,(s*a,y,h/2),(.215,.215,h))
                if i==6:
                    for z,limit in ((.38,3.02),(3.02,h-.07)):
                        # Braces stop inside the corner bay, clear of the shutters.
                        beam('Oak',(s*(a-.04),y,z),(s*(a-.88),y,limit),.16)
                        for x in (1.52,a-.88):
                            box('Oak',(s*x,y,(z+limit)/2),(.15,.19,limit-z))
                        if not far:
                            for x in (1.52,a-.88):
                                box('Iron',(s*x,y+(.107 if y>0 else -.107),z+.12),(.04,.031,.04),(0,pi/4,0))
            if i==6:
                for yy in (-3.81,-1.05,1.05,3.81):
                    box('Oak',(s*a,yy,(h+.32)/2),(.19,.16,h-.32))
            for z in ([.38,3.02] if tall else [.38]):
                box(trim,(0,s*b,z),(w+.24,.17,.15))
                box(trim,(s*a,0,z),(.17,d,.15))
            for z in ([1.73,4.27] if tall else [1.73]):
                if not gate and i!=11:
                    window(s*a,-d*.22,z,s)
                    window(s*a,d*.22,z,s)
                    window(s*a*.59,-b,z)
                    window(s*a*.59,b,z,back=True)
                elif gate:
                    for j in (-1,1):window(s*a,j*d*.21,h-.9,s,1.58,.81)
        width=w*.56 if gate else 1.35
        top=h-.42 if gate else 2.56
        box('Soot',(0,-b-.104,(top+.26)/2),(width+.08,.086,top-.24))
        n=2 if far else 2*round(width/.34)
        for j in range(n):
            box(paint,((j+.5-n/2)*width/n,-b-.18,(top+.32)/2),(width/n-.008,.092,top-.32))
        for s in (-1,1):
            box(trim,(s*(width/2+.094),-b-.19,top/2),(.165,.23,top))
            if not far:
                for z in (.65,top-.27):
                    box('Iron',(s*width*.36,-b-.257,z),(.26*width,.063,.078))
                    for f in (.256,.376,.467):
                        box('Copper',(s*width*f,-b-.299,z),(.024,.022,.024),(0,pi/4,0))
                if gate:beam('Oak',(s*.082,-b-.24,.51),(s*(width/2-.14),-b-.24,top-.16),.14)
        box('Iron',(.21,-b-.244,1.36),(.105,.044,.36))
        box('Copper',(.21,-b-.30,1.36),(.043,.062,.243))
        if not far:
            for z in (1.24,1.48):
                box('Copper',(.21,-b-.286,z),(.052,.085,.043))
        box(trim,(0,-b-.19,top+.09),(width+.46,.26,.18))
        box('Stone',(0,-b-.46,.14),(width+.51,.89,.28))
        if i in (4,7,8,9):
            span=1.37 if i!=4 else 1.79
            box('Slate',(0,-b-.8,2.86),(2*span,1.79,.14),(.21,0,0))
            for s in (-1,1):
                box(trim,(s*(span-.18),-b-1.46,1.34),(.156,.16,2.68))
                beam(trim,(s*(span-.18),-b-1.46,1.93),(s*(span-.81),-b-1.46,2.61),.106)
        if i in (4,6,7,8,9):
            for z,l,k in ((h+rise,.56,2.38),(h+rise+1.13,.77,.16)):
                box('Stone',(.97,b*.43,z),(l,l,k))
    # Stepped gables sit inside the sloping fascia.
    for s in (-1,1):
        if not well:
            box(trim,(0,s*b,h-.07),(w+.38,.21,.23))
            if not far:
                for x in (-a+.13,a-.13):
                    for z in (h-.12,h-.03):
                        box('Iron',(x,s*(b+.116),z),(.046,.036,.046),(0,pi/4,0))
            box(trim,(s*a,0,h-.07),(.19,d,.2))
            count=18 if far else 36
            for j in range(count):
                x=(j+.5-count/2)*w/count
                high=rise*(1-abs(x)/a)
                box(wall,(x,s*b,h+high/2-.055),(w/count,.114,high+.11))
            if rise>1.38 and i!=11:
                window(0,s*b,h+.61,width=.88,height=.73,back=s>0)
                if not far:
                    beam(trim,(s*a*.84,-b-.07,h),(s*.41,-b-.07,h+rise*.74),.128)
        run=a+(.17 if well else .43)
        slope=atan2(rise,a)
        length=run/cos(slope)
        z=h+rise-run*.5*rise/a
        box('Slate',(s*run/2,0,z),(length+.05,d+.86,.165),(0,s*slope,0))
        # Overlapping courses cast short shadows without separate materials.
        courses=max(4,round(length/(.46 if far else .26)))
        for j in range(courses):
            u=(j+.5)/courses
            box('Slate',(s*run*u,0,h+rise-u*run*rise/a+.099/cos(slope)),
                (length/courses+.018,d+.87,.048),(0,s*(slope-.093),0))
        for y in (-b-.44,b+.44):
            box(trim,(s*run/2,y,z-.045),(length+.15,.126,.238),(0,s*slope,0))
            if not far:box('Honey',(s*run/2,y,z+.082),(length+.18,.155,.048),(0,s*slope,0))
        if not far and not well:
            for j in range(int(d/.59)):
                box('Oak',(s*(a+.142),-b+.29+j*.59,h-.24),(.64,.096,.137),(0,s*slope,0))
    box('Iron',(0,0,h+rise+.151),(.27,d+1.05,.16))
    if i==11:
        box('Oak',(0,-b-.4,6.74),(.63,1,.63))
        for j in range(4):
            t=j*pi/2+.62
            def vane(u,v,l,k,m):
                box(m,(u*cos(t)-v*sin(t),-b-(.89 if m=='Lime' else .97),6.74+u*sin(t)+v*cos(t)),(l,.128,k),(0,-t,0))
            vane(3.17,0,6.34,.19,'Oak')
            vane(4.01,.92,4.69,.105,'Honey')
            vane(4.01,.45,4.64,.8,'Lime')
            if not far:
                for k in range(12):vane(1.69+k*.42,.46,.057,1.15,'Oak')

    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    if far:
        me.materials.append(mats[-1])
        col=me.color_attributes.new(name='Col',type='FLOAT_COLOR',domain='POINT')
        # Linear means of the shaded finishes, independent of the glTF preview tints.
        distant=dict(Cedar=(.083,.045,.022),Oak=(.032,.017,.009),Honey=(.119,.067,.028),
                     Slate=(.029,.035,.041),Stone=(.139,.119,.093),Red=(.127,.013,.008),
                     Green=(.011,.036,.015),Blue=(.01,.028,.039),Lime=(.52,.46,.34),Plaster=(.42,.335,.238))
        colors=[distant.get(k,v) for k,v in palette.items()]
        for j,c in enumerate(col.data):c.color=(*colors[slots[j//8*6]],1)
    else:
        for m in mats: me.materials.append(m)
        for face,slot in zip(me.polygons,slots): face.material_index=slot
    if not far:
        building_surface.bake(me,faces,verts,ends,mats)
    uv=me.uv_layers.new(name='SurfaceMetres')
    for loop,val in zip(uv.data,tex):loop.uv=val
    obj=bpy.data.objects.new(name,me)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    if not far:
        bevel=obj.modifiers.new('Hand eased edges','BEVEL')
        bevel.width=.006;bevel.segments=1;bevel.harden_normals=True
        bevel.use_clamp_overlap=True
        bpy.ops.object.modifier_apply(modifier=bevel.name)
    mesh=obj.data
    assert not mesh.validate()
    mesh.calc_loop_triangles()
    print('triangles',len(mesh.loop_triangles),'size',list(obj.dimensions))
    dest=out/('buildings_lod' if far else 'buildings')
    dest.mkdir(parents=True,exist_ok=True)

    bpy.ops.export_scene.gltf(filepath=str(dest/(name+'_deski.glb')),use_selection=True,export_vertex_color="ACTIVE",export_all_vertex_colors=False,export_yup=True,export_animations=False)
    bpy.data.objects.remove(obj,do_unlink=True)

plans={
 'kram_wedkarski':(9,4,3.3,1.58,'Cedar'),
 'kram_z_przynetami':(6,3.5,3.1,1.14,'Honey'),
 'skup_ryb':(7,4.7,3.2,1.69,'Blue'),
 'targ_rybny':(8,5.1,3.3,1.27,'Cedar'),
 'gildia_wedkarzy':(11,7,5.59,2.38,'Stone'),
 'postoj_wozow':(4.1,2.42,2.71,1,'Cedar'),
 'dom_mur_pruski':(10,11,5.67,3.26,'Plaster'),
 'chata_z_bali':(8,6,3.32,2.12,'Cedar'),
 'czerwony_dom_skandynawski':(9,8.52,5.61,2.54,'Red'),
 'kamienny_dom_lupek':(9,7.6,3.48,2.73,'Stone'),
 'stodola':(10,15,4.6,3.44,'Cedar'),
 'wiatrak_kozlak':(4.9,5,8,2.27,'Cedar'),
 'szopa_na_lodzie':(7,9,3.61,1.75,'Blue'),
 'studnia_z_daszkiem':(2.17,1.49,2.52,.62,'Cedar')}
for i,(name,spec) in enumerate(plans.items()):
    for far in (False,True):build(i,name,spec,far)

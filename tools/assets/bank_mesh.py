import bpy,json,sys,math,random
from pathlib import Path
from mathutils import Vector
out=Path(sys.argv[sys.argv.index('--')+1])
rng=random.Random(124)
bpy.ops.wm.read_factory_settings(use_empty=True)
m=bpy.data.materials.new('Shore')
m.use_nodes=True
m.use_backface_culling=False
attr=m.node_tree.nodes.new('ShaderNodeVertexColor')
attr.layer_name='Col'
m.node_tree.links.new(attr.outputs['Color'],m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
for name,curves in json.loads((out/'bank.json').read_text()).items():
    vs=[];fs=[];colors=[]
    def add(p,shade):
        vs.append(tuple(p*.001))
        colors.append((*[v*shade for v in tint],min(1,max(0,p.z/1200))))
        return len(vs)-1
    for kind,coords,width in curves:
        path=[Vector(v) for v in coords]
        tint=rng.choice([(.28,.11,.025),(.43,.25,.048),(.17,.067,.013)]) if name=='LeafFall' else rng.choice([(.16,.27,.036),(.09,.19,.021),(.24,.31,.053),(.25,.22,.046)])
        if kind=='stem':
            for j in range(5):
                d=Vector((math.cos(j*math.tau/5),math.sin(j*math.tau/5),0))
                add(path[0]+width*d,.44);add(path[1]+3*d,.97)
            for j in range(5):
                a=len(vs)-10+j*2;b=len(vs)-10+(j+1)%5*2
                fs.append((a,b,b+1,a+1))
        else:
            side=Vector((0,0,1)).cross(path[-1]-path[0]).normalized()
            for j,p in enumerate(path):
                q=j/6
                leaf=name=='LeafFall'
                w=width*((.03+.97*math.sin(q*math.pi)) if leaf else (.03+(1-q)**.64))
                shade=.78 if leaf else .44+.72*q
                a=add(p-side*w,shade)
                add(p+Vector((0,0,.32*w)),shade*1.35)
                add(p+side*w,shade*.82)
                if j:fs.extend([(a-3,a,a+1,a-2),(a-2,a+1,a+2,a-1)])
    me=bpy.data.meshes.new(name)
    me.from_pydata(vs,[],fs)
    assert not me.validate()
    me.materials.append(m)
    me.color_attributes.new(name='Col',type='FLOAT_COLOR',domain='POINT').data.foreach_set('color',[x for c in colors for x in c])
    o=bpy.data.objects.new(name,me)
    bpy.context.collection.objects.link(o)
    print(name,len(fs)*2)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'bank.blend'))
bpy.ops.export_scene.gltf(filepath=str(out/'bank.glb'),export_yup=True,export_vertex_color='ACTIVE',export_all_vertex_colors=True)

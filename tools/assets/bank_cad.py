"""FreeCAD. Fan-shaped Cyperus stems and blade centre curves in mm."""
import FreeCAD as App
import Part
import json,sys,random,math
from pathlib import Path
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
V=App.Vector
guides=[]
for radius,pts in json.loads((out/'common_reed.json').read_text()):
    xyz=[V(*p) for p in pts]
    if radius:
        for i,(a,b) in enumerate(zip(xyz,xyz[1:])):
            dr=.55*radius/(len(xyz)-1)
            guides.append(Part.makeCone(radius-dr*i,radius-dr*(i+1),(b-a).Length,a,b-a))
    else:
        guide=Part.BSplineCurve()
        guide.interpolate(xyz)
        guides.append(guide.toShape())
reed=Part.makeCompound(guides)
assert reed.isValid()
reed.exportStep(str(out/'common_reed.step'))
rng=random.Random(736)
data={}
for name,count in [('Umbels',5),('Sedge',37),('LeafFall',9)]:
    curves=[]
    parts=[]
    for i in range(count):
        a=i*2.39996
        base=V(math.cos(a),math.sin(a),0)*rng.uniform(14,150)
        stem=name=='Umbels'
        dry=name=='LeafFall'
        if stem:
            tip=base+V(60*math.cos(a),60*math.sin(a),rng.uniform(520,990))
            parts.append(Part.makeCone(5,3,(tip-base).Length,base,tip-base))
            curves.append(['stem',[list(base),list(tip)],5])
            base=tip
        for j in range(13 if stem else 1):
            t=a+j*2.4
            d=V(math.cos(t),math.sin(t),0)
            if dry:
                L=rng.uniform(62,125);H=6;drop=4;width=L*.21
            elif stem:
                L=rng.uniform(95,235);H=rng.uniform(27,90);drop=rng.uniform(55,165);width=rng.uniform(4,9)
            else:
                L=rng.uniform(75,370);H=rng.uniform(240,630);drop=L*.58;width=rng.uniform(6,15)
            c=Part.BezierCurve()
            c.setPoles([base,base+d*(L*.14)+V(0,0,H*.75),base+d*(L*.80)+V(0,0,H),base+d*L+V(0,0,H-drop)])
            parts.append(c.toShape())
            curves.append(['blade',[list(c.value(n/6)) for n in range(7)],width])
    compound=Part.makeCompound(parts)
    assert compound.isValid()
    compound.exportStep(str(out/(name+'.step')))
    data[name]=curves
(out/'bank.json').write_text(json.dumps(data))

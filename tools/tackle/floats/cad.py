"""Run with the Python distributed with FreeCAD. Z=0 is the target waterline."""
import FreeCAD as App
import Part
import json, sys, math
from pathlib import Path
V=App.Vector
axis=V(0,0,1)

def make(row, folder):
    h,k,a,r,s,p = (row[key] for key in ("body_mm","keel_mm","antenna_mm","antenna_r","keel_r","peak"))
    bottom=-h-k
    def shape(radius):
        mid=-h*(1-p)
        def curve(points):
            b=Part.BezierCurve()
            b.setPoles([V(x,0,z) for x,z in points])
            return b
        lower=curve([(s,-h),(s+(radius-s)*.4,-h),(radius,mid-h*p*.51),(radius,mid)])
        upper=curve([(radius,mid),(radius,mid*.52),(r+(radius-r)*.30,0),(r,0)])
        edges=[Part.makeLine(V(0,0,-h),V(s,0,-h)),lower.toShape(),upper.toShape(),
               Part.makeLine(V(r,0,0),V()),Part.makeLine(V(),V(0,0,-h))]
        return Part.Face(Part.Wire(edges)).revolve(V(),axis,360),lower,upper
    wire=round(max(.095,min(.39,s*.28)),3)
    eye=round(max(.61,wire*4),3)
    # Bottom eye tangent to stem. Fixed floats also have a side line guide.
    eyes=[[0,bottom-eye-wire,eye,wire]]
    if row["mount"]=="fixed": eyes.append([r+eye+wire,wire,eye,wire])
    target=row["displacement_g"]*1000
    stem=Part.makeCylinder(s,k,V(0,0,bottom))
    rings=[Part.makeTorus(R,t,V(x,0,z),V(0,1,0)) for x,z,R,t in eyes]
    needed=target-stem.Volume-rings[0].Volume
    # Volume is quadratic in the widest radius for these fixed axial Bezier controls.
    base=max(r,s)
    v0,v1,v2=[shape(base+i)[0].Volume for i in (0,1,2)]
    A=(v2-2*v1+v0)/2
    B=v1-v0-A
    radius=base+2*(needed-v0)/(B+math.sqrt(B*B+4*A*(needed-v0)))
    body,lower,upper=shape(radius)
    actual=body.Volume+stem.Volume+rings[0].Volume
    if radius<=base or abs(actual-target)>.1: raise ValueError((row['id'],actual,target))
    cap=Part.makeSphere(r,V(0,0,a-r),axis,0,90)
    parts=[body,stem,Part.makeCylinder(r,a-r),cap,*rings]
    if not all(x.isValid() and x.Volume>0 for x in parts): raise ValueError(row['id'])
    dst=folder/(row['id']+".step")
    Part.makeCompound(parts).exportStep(str(dst))
    if dst.stat().st_size<1000: raise ValueError(dst)
    profile=[]
    for b in (lower,upper):
        for j in range(0 if not profile else 1,17):
            v=b.value(j/16)
            profile.append([round(v.x,6),round(v.z,6)])
    row.update(profile=profile,eyes=eyes,diameter_mm=round(2*radius,3),
               length_mm=round(a-bottom+2*(eye+wire),3),volume_mm3=round(actual,4))

root=Path(sys.argv[1])
rows=json.loads((root/"specs.json").read_text(encoding="utf-8"))
for row in rows: make(row,root)
(root/"cad.json").write_text(json.dumps(rows,ensure_ascii=False),encoding="utf-8")

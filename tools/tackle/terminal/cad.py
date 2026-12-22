import FreeCAD as App
import Part
import json,sys,math,zipfile,tempfile,os
from pathlib import Path
V=App.Vector
Z=V(0,0,1)
def shape(kind,mat,*data):
    if kind=='lathe':
        pts=[V(x,0,z) for x,z in data[0]]
        return Part.Face(Part.makePolygon(pts+[pts[0]])).revolve(V(),Z,360)
    if kind=='box':
        x,y,z,w,d,h,a=data
        b=Part.makeBox(w,d,h,V(-w/2,-d/2,-h/2))
        b.rotate(V(),Z,math.degrees(a))
        b.translate(V(x,y,z))
        return b
    if kind=='coil':
        R,w,h,a,t=data
        path=Part.makeHelix(h*2*math.pi/a,h,R)
        section=Part.Wire([Part.makeCircle(w,V(R,0,0),V(0,R,h/a))])
        b=Part.Wire(path.Edges).makePipeShell([section],True,True)
        b.rotate(V(),Z,math.degrees(.16))
        b.translate(V(0,0,-h/2))
        return b
    if kind=='loop':
        R,w,z,x,y=data
        return Part.makeTorus(R,w,V(x+R,y,z))
    R,w,z,x,vertical=data
    return Part.makeTorus(R,w,V(x,0,z),V(0,1,0) if vertical else Z)

def process(folder):
    rows=json.loads((folder/'input.json').read_text(encoding='utf8'))
    with tempfile.TemporaryDirectory(dir=folder) as tmp, zipfile.ZipFile(folder/'step.zip','w',zipfile.ZIP_DEFLATED,compresslevel=2) as archive:
        for i,row in enumerate(rows):
            parts=[shape(*p) for p in row['parts']]
            assembly=Part.makeCompound(parts)
            if not assembly.isValid() or any(p.Volume<=0 for p in parts): raise ValueError(row['id'])
            if row['category']=='sinkers' and abs(parts[0].Volume*.001*row['density']-row['mass_g'])>.001:
                raise ValueError('mass '+row['id'])
            path=Path(tmp)/(row['id']+'.step')
            assembly.exportStep(str(path))
            if path.stat().st_size<1000: raise ValueError(path)
            archive.write(path,path.name)
            path.unlink()
            bounds=assembly.optimalBoundingBox()
            row['cad_mm']=[round(x,5) for x in (bounds.XLength,bounds.YLength,bounds.ZLength)]
            if i%100==99: print(row['id'],flush=True)
    (folder/'cad.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
for arg in sys.argv[1:]: process(Path(arg))

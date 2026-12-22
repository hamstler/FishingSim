"""Run the standard reed export and share centre curves with FreeCAD."""
import json,math,runpy
from pathlib import Path
from mathutils import Vector
g=runpy.run_path(str(Path(__file__).with_name('common_reed.py')))
stalk,axis=g['stalk'],g['stalk_dir']
curves=[]
def record(points,radius=0):
    curves.append([radius,[list(p*1000) for p in points]])
for c in g['plan']():
    record([stalk(c,t/14) for t in range(15)],c.radius*1000)
    if c.plume:record([g['rachis'](c,t/8) for t in range(9)])
    for leaf in c.leaves:
        t=leaf['t']
        a=axis(c,t)
        out=Vector((math.cos(leaf['phi']),math.sin(leaf['phi']),0))
        out=(out-a*out.dot(a)).normalized()
        pts=[stalk(c,t)+a*.02]
        for j in range(1,8):
            angle=leaf['pitch']+leaf['droop']*(j/7)**1.4
            pts.append(pts[-1]+(a*math.cos(angle)+out*math.sin(angle)).normalized()*(leaf['length']/7))
        record(pts)
g['OUT'].with_suffix('.json').write_text(json.dumps(curves))

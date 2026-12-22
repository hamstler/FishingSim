"""Reposition the active village square from original authored JSON and FFH shore distances."""
from pathlib import Path
import math,struct,json,sys,re
base=Path(sys.argv[1])
target=Path(sys.argv[2])
for p in sorted(base.glob('Terrain/*/surface.ffh')):
 name=p.parent.name
 source=(base/'data/locations'/(name+'.json')).read_text(encoding='utf-8-sig')
 loc=json.loads(source)
 if loc.get("Streets",[]) and len(loc["Streets"])>0 and loc["Streets"][0].startswith("0,0,"): raise ValueError('Use original location data')
 b=p.read_bytes()
 _,x,z,s,w,h=struct.unpack_from('<6i',b);W=(w-1)*s;H=(h-1)*s
 B=70*(W+H);sc=(B+math.sqrt(B*B-4*W*H*(4900-.7*(W-70)*(H-70))))/(2*W*H)
 def sample(a,c,grid=1):
    return struct.unpack_from('<f',b,24+4*(w*h*grid+round((c/sc-z)/s)*w+round((a/sc-x)/s)))[0]*(sc if grid else 1)
 buildings=[e.split(',') for e in loc['Buildings']]
 service={'tackle':(-15,0),'general':(-15,0),'fishbuyer':(15,0),'bait':(-16,17),'office':(16,18),'market':(0,19),'busstop':(8,-8)}
 if not any(k[0]=='fishbuyer' for k in buildings): service['office']=(15,0)
 service['smokehouse']=(-28,10) if any(k[0]=='bait' for k in buildings) else (-14,16)
 if name=='staw':service['smokehouse']=(0,13)
 old=loc['PlazaCenter']
 others=[(float(e[1])+(sc-1)*old['X'],float(e[2])+(sc-1)*old['Y']) for e in buildings if e[0] not in service and e[0] not in ('boat','lamp','bench','signpost','villager','crates')]
 best=None
 for distance in range(19,46):
    for deg in range(-150,151,3):
        t=math.radians(deg);sn=math.sin(t);cs=math.cos(t)
        def point(u,v):return (round(u*cs+(v+distance)*sn,2),round(-u*sn+(v+distance)*cs,2))
        plaza=point(0,0)
        if sample(*plaza)>-11:continue
        pos={e[0]:point(*service[e[0]]) for e in buildings if e[0] in service}
        safety=min(-sample(*v)-({'busstop':4,'smokehouse':5.5}.get(kind,10)) for kind,v in pos.items())
        if safety<0: continue
        if any(sample(*(a*q for a in plaza))>1 for q in (.2,.4,.6,.8)):continue
        clearance=min((math.dist(v,o) for v in [plaza,*pos.values()] for o in others),default=100)
        heights=[sample(*v,0) for v in [plaza,*pos.values()]]
        score=distance+max(0,17-clearance)*5+max(0,3-safety)*1.6+max(heights)*.9+3*(max(heights)-min(heights))
        if best and best[0]<=score:continue
        best=(score,plaza,pos,clearance,safety,[point(-10,0),point(10,0),point(-10,11),point(10,11),point(0,11),point(-5,-6),point(5,6)])
 if not best: raise ValueError(name)
 _,plaza,pos,clearance,safety,(l,r,u,v,m,post,lamp)=best
 def fmt(a):return ','.join(str(round(x,3)) for x in a)
 offset=[q*(1/sc-1) for q in plaza]
 def enc(a):return fmt([a[i]+offset[i] for i in range(2)])
 loc['PlazaCenter']=dict(X=round(plaza[0]/sc,3),Y=round(plaza[1]/sc,3))
 def move(a):return [a[0]+old['X']*(sc-1),a[1]+old['Y']*(sc-1)]
 new=[]
 for e in buildings:
    if e[0] in pos:new.append(e[0]+','+enc(pos[e[0]]))
    else:new.append(e[0]+','+enc(move(list(map(float,e[1:3]))))+''.join(','+t for t in e[3:]))
 new+=['signpost,'+enc(post),'lamp,'+enc(lamp)]
 loc['Buildings']=new
 streets=[]
 if 'Streets' not in loc: source=source.replace('"Buildings":','"Streets": [\n ],\n "Buildings":')
 for st in loc.get('Streets',[]):
    a=list(map(float,st.split(',')))
    streets.append(enc(move(a[:2]))+','+enc(move(a[2:])))
 loc['Streets']=[enc(a)+','+enc(c) for a,c in [((0,0),plaza),(l,r),(l,u),(r,v),(u,v),(plaza,m)]]+streets
 for field in ('PlazaCenter','Buildings','Streets'):
    text=json.dumps(loc[field],ensure_ascii=False,indent=1).replace('\n','\n ')
    source,count=re.subn('"'+field+'": [\\[{].*?\\n [\\]}]',lambda _: '"'+field+'": '+text,source,flags=re.S)
    assert count==1 and json.loads(source)[field]==loc[field]
 (target/(name+'.json')).write_text(source,encoding='utf8')
 print(name,plaza,'max',round(max(math.hypot(*v) for v in pos.values())), 'clearance',round(clearance),'dry margin',round(safety,1))

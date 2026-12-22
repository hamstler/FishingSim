"""Dimensions in mm, nominal game stats. A profile is a closed r,z section."""
import math
from math import pi,cos,sin
KINDS=('lines','leaders','sinkers','feeders')
# family, use, line type, tensile coefficient, visibility, stretch, minimum diameter
LINES=[
 ('Mgła','lekki spławik',0,72,.72,.92,.09),
 ('Łąka','łowienie przy roślinach',0,80,.81,.82,.16),
 ('Toń','odległościówka',0,77,.76,.76,.13),
 ('Kamień','grunt na żwirze',0,82,.89,.73,.23),
 ('Zryw','spinning ultralekki',1,180,.95,.08,.07),
 ('Prąd','spinning w nurcie',1,163,.98,.12,.13),
 ('Głębia','ciężki feeder',1,154,.92,.10,.18),
 ('Szkło','czysta woda',2,67,.48,.42,.12),
 ('Rafa','dno z muszlami',2,72,.53,.45,.21),
 ('Jezioro','karp na dystansie',0,86,.86,.88,.25)]
LEADS=[
 ('Nitka','ukleja',.075,65,.58,.02,120),('Płoć','delikatny spławik',.095,69,.65,.03,160),
 ('Lin','rośliny',.15,78,.75,.05,180),('Leszcz','klasyczny feeder',.12,75,.62,.03,400),
 ('Karp','włos',.2,154,.87,.14,90),('Amur','zestaw na kulkę',.23,148,.89,.15,150),
 ('Okoń','lekki jig',.15,69,.51,.07,250),('Sandacz','opad',.24,73,.55,.09,300),
 ('Stal','szczupak w zielsku',.22,123,.98,.94,150),('Tytan','duże przynęty',.25,145,.92,.98,180)]
# body radius fractions from lower end to upper, aspect, starting grams
WEIGHTS=[
 ('Oliwka','spławik przelotowy',[.33,.79,1,.79,.33],1.7,.3),
 ('Kula','lekki grunt',[.36,.81,.97,1,.97,.81,.36],.94,1),
 ('Gruszka','rzut karpiowy',[.48,.96,1,.89,.69,.43,.28],1.6,10),
 ('Rakieta','daleki rzut',[.38,.81,.99,1,.93,.75,.42,.23],2.65,14),
 ('Beczka','łowienie z łodzi',[.74,1,1,1,.74],1.2,5),
 ('Pałeczka','między kamieniami',[.65,1,1,1,1,1,.65],4.6,2),
 ('Stożek','łowienie w roślinach',[.99,1,.83,.68,.51,.32,.22],1.9,4),
 ('Wrzeciono','przepływanka',[.25,.58,.89,1,.89,.58,.25],2.9,.6),
 ('Dzwon','głęboka rynna',[.83,1,.92,.64,.49,.42,.38],1.1,18),
 ('Podwójna kropla','grunt na piasku',[.43,1,.89,.6,.81,.93,.38],1.94,9)]
CAGES=[
 ('Mini','małe porcje na kanał',14,19,6,3),('Płoć','drobna frakcja',17,23,10,5),
 ('Zatoka','spokojna woda',20,27,8,4),('Leszcz','zanęta z robakami',22,34,10,4),
 ('Odra','nurt rzeczny',23,30,11,5),('Tunel','długi rzut',17,44,8,5),
 ('Wisła','głęboki nurt',25,42,12,6),('Karp','gruby pellet',30,36,8,3),
 ('Zapas','wstępne nęcenie',34,48,10,4),('Delta','duża rzeka',28,52,12,6)]
def item(kind,n):
    f,t=divmod(n-1,100)
    j,k=divmod(t,10)
    r=dict(id=kind+'_'+str(n).zfill(4),category=kind)
    parts=[]
    def lathe(mat,p): parts.append(['lathe',mat,p])
    def tube(mat,ri,ro,a,b): lathe(mat,[(ri,a),(ro,a),(ro,b),(ri,b)])
    def ring(mat,R,w,z,x=0,vertical=False): parts.append(['ring',mat,R,w,z,x,vertical])
    def bar(mat,x,y,z,w,d,h,angle=0): parts.append(['box',mat,x,y,z,w,d,h,angle])
    if kind=='lines':
        fam,use,typ,coef,vis,stretch,base=LINES[f]
        d=round(base+.012*j,3)
        m=[25,50,75,100,125,150,200,250,300,500][k]
        r.update(kind=typ,material=['monofilament','plecionka','fluorocarbon'][typ],
                 diameter_mm=d,length_m=m,strength_kg=round(coef*d*d,2),visibility=vis,stretch=stretch)
        core=17+1.25*f+.4*j
        h=8+k*1.35+.3*f
        R=(core**2+1000*m*d*d/(4*h*.82))**.5
        tube('dark',6,core,-h/2,h/2)
        for z in (-h/2-1.6,h/2):
            lathe('dark',[(6,z),(R+2,z),(R+2.55,z+.4),(R+2.55,z+1.2),(R+2,z+1.6),(6,z+1.6)])
        tube('accent',7,R+1,h/2+1.6,h/2+1.8)
        tube('ink',9,R-1,h/2+1.8,h/2+1.9)
        tube('metal',6.2,7,-h/2-1.7,h/2+2)
        tube('thread',core,R,-h/2,h/2)
        for i in range(7): ring('thread',R,min(.09,(R-core)*.45),(i-3)*h/7)
        label=f'{d:.3f} mm · {m} m'
    elif kind=='leaders':
        fam,use,base,coef,vis,bite,L=LEADS[f]
        d=round(base+.009*j,3)
        length=L+([25,30,30,80,10,15,50,60,25,25][f])*k
        r.update(material=['nylon','nylon','nylon','nylon','plecionka','plecionka','fluorocarbon','fluorocarbon','stal','tytan'][f],
            diameter_mm=d,length_mm=length,strength_kg=round(coef*d*d,2),visibility=vis,bite_proof=bite)
        # One continuous open coil between the two terminal loops, measured along its centre.
        turns=max(1,round(length/135))
        angle=2*pi*turns-.32
        pitch=d*1.65*turns
        R=math.sqrt(length**2-pitch**2)/angle
        parts.append(['coil','thread',R,d/2,pitch,angle,turns])
        for sign in (-1,1):
            x=R*cos(.16);y=sign*R*sin(.16);z=-sign*pitch/2
            size=.62+2*d+.04*f
            parts.append(['loop','metal' if f>=8 else 'thread',size,d*.56,z,x,y])
            bar('accent',x,y,z,1.6*d,3*d,1.7*d)
        label=f'{d:.3f} mm · {length} mm'
    elif kind=='sinkers':
        fam,use,shape,aspect,start=WEIGHTS[f]
        density=[11.34,7.85,8.5,17.5,7.14][k%5]
        g=round(start*(1+.45*j)*(1+.075*k),2)
        bore=min(.28+.035*k+.018*j,.32*g**.33)
        aspect*=.91+.02*k
        factor=sum((a*a+a*b+b*b)/3 for a,b in zip(shape,shape[1:]))/(len(shape)-1)
        lo,hi=0,80
        for _ in range(45):
            R=(lo+hi)/2
            if pi*2*aspect*R*(factor*R*R-bore*bore)*density/1000<g: lo=R
            else: hi=R
        h=2*aspect*R
        assert min(shape)*R>bore
        lathe('weight',[(bore,-h/2)]+[(R*v,h*(i/(len(shape)-1)-.5)) for i,v in enumerate(shape)]+[(bore,h/2)])
        r.update(mass_g=g,material=['ołów','stal','mosiądz','stop wolframu','cynk'][k%5],density=density,bore_mm=round(2*bore,3),length_mm=round(h,3))
        label=f'{g:g} g · {h:.2f} mm · '+r['material']
    else:
        fam,use,D,H,bars,ribs=CAGES[f]
        R=D/2+.38*j
        h=H+1.5*k
        w=.29+.013*j+.009*k
        for i in range(ribs):
            ring('wire',R,w,h*(i/(ribs-1)-.5))
        for i in range(bars):
            a=2*pi*i/bars
            bar('wire',R*cos(a),R*sin(a),0,1.6*w,1.6*w,h,a)
        width=R*1.2
        thick=1.3+.36*j+.13*k+.24*f
        bar('weight',R+thick/2,0,0,thick,width,h)
        ring('metal',2,.38,h/2+2.1,R,True)
        ballast=thick*width*h*11.34/1000
        steel=((ribs*2*pi*R*w*w*pi+bars*(1.6*w)**2*h)+4*pi*pi*.38**2)*.00785
        r.update(mass_g=round(ballast+steel,2),ballast_g=round(ballast,2),capacity_ml=round(pi*(R-w)**2*h/1000,2),
                 diameter_mm=round(R*2,2),length_mm=h,ribs=ribs,bars=bars,material='stal i ołów')
        label=f"{r['mass_g']} g · {r['capacity_ml']} ml"
    r.update(family=fam,purpose=use,name=fam+' '+label,finish=f,parts=parts)
    return r

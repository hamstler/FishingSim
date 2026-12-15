"""Grafts the V0.3 angler's hands (separate fingers, MakeHuman weights) onto the Meshy v05 body.
python graft.py V05.glb V03.glb OUT.glb [--measure]
Each V0.3 hand vertex is carried from V0.3's bind pose onto v05's by its own bones (R_b = B05_b . scale_b . B03_b^-1, the
skin's weights blending them); v05's own hand skin is dropped (its fingers are one fused shell); the graft reaches 3 cm
up under the shirt's cuff, pulled inside the cuff where it is thicker; the V0.3 skin pictures are toned to v05's hand colour."""
import sys,os,io,numpy as np,pygltflib
from PIL import Image
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from glbio import Glb
V5,V3,OUT=sys.argv[1:4]; MEASURE='--measure' in sys.argv
G5=Glb(V5); G3=Glb(V3); g5=G5.g; g3=G3.g
def bind(G):
    g=G.g; return [g.nodes[j].name for j in g.skins[0].joints], np.linalg.inv(G.view(g.skins[0].inverseBindMatrices).reshape(-1,4,4).transpose(0,2,1))
n5,B5=bind(G5); n3,B3=bind(G3); assert n5==n3
J5=lambda n:B5[n5.index(n)][:3,3]; J3=lambda n:B3[n3.index(n)][:3,3]
FING=['index','middle','ring','pinky','thumb']
CHILD={}
for s in 'rl':
    CHILD['hand_'+s]='middle_01_'+s; CHILD['lowerarm_'+s]='hand_'+s
    for f in FING:
        for k in (1,2,3): CHILD[f'{f}_0{k}_{s}']=f'{f}_0{k+1}_{s}' if k<3 else f'{f}_04_leaf_{s}'
R=np.zeros((65,4,4))
for i,n in enumerate(n5):
    s=1.0
    if n in CHILD:
        c=CHILD[n]; s=np.clip(np.linalg.norm(J5(c)-J5(n))/max(np.linalg.norm(J3(c)-J3(n)),1e-6),0.85,1.2)
        if n.startswith('lowerarm'): s=np.clip(np.linalg.norm(J5('middle_01_'+n[-1])-J5('hand_'+n[-1]))/np.linalg.norm(J3('middle_01_'+n[-1])-J3('hand_'+n[-1])),0.85,1.2)
    R[i]=B5[i]@np.diag([s,s,s,1])@np.linalg.inv(B3[i])
def side_frame(Jf,s):
    h=Jf('hand_'+s); a=Jf('middle_01_'+s)-h; return h,a/np.linalg.norm(a)
FIT_IN=False   # (0.22.12, the user's photo of a wrist: the forearm keeps its own shape, the sleeve is widened round it)
BACK=0.08   # metres of wrist under the cuff (0.22.12: 8 cm, v05's own pale faceted forearm skin under the cuff is dropped as far)
def acc(G,ai): return G.view(ai)
new_meshes={}
for lvl,name in enumerate(['Body','Body_LOD1','Body_LOD2']):
    m3=[m for m in g3.meshes if m.name==name][0]; p3=m3.primitives[0]
    P=acc(G3,p3.attributes.POSITION).astype(np.float64); N=acc(G3,p3.attributes.NORMAL).astype(np.float64)
    UV=acc(G3,p3.attributes.TEXCOORD_0); UV1=acc(G3,p3.attributes.TEXCOORD_1); J=acc(G3,p3.attributes.JOINTS_0); W=acc(G3,p3.attributes.WEIGHTS_0)
    I=acc(G3,p3.indices).reshape(-1,3)
    keepv=np.zeros(len(P),bool)
    for s in 'rl':
        h,a=side_frame(J3,s); t=(P-h)@a; r=np.linalg.norm((P-h)-np.outer(t,a),axis=1)
        arm=[n3.index(n) for n in n3 if n.endswith('_'+s) and (n.startswith(('hand','lowerarm')) or n.startswith(tuple(FING)))]
        mine=np.where(np.isin(J,arm),W,0).sum(1)>0.5
        keepv|=(t>-BACK)&mine
    tri=I[keepv[I].all(1)]
    used=np.unique(tri); remap=-np.ones(len(P),int); remap[used]=np.arange(len(used))
    # carry onto v05's bind by the vertex's own bones
    M=np.einsum('vk,vkij->vij',W[used].astype(np.float64),R[J[used]])
    Pn=np.einsum('vij,vj->vi',M[:,:3,:3],P[used])+M[:,:3,3]
    Nn=np.einsum('vij,vj->vi',M[:,:3,:3],N[used]); Nn/=np.linalg.norm(Nn,axis=1,keepdims=True)
    # under the v05 cuff the wrist hugs the sleeve all round (0.22.11, the user: a see-through gap between the wrist and
    # the cuff; pulled in to 85 % of the sleeve's narrowest radius it left 4 mm open where the cuff is wider): each
    # vertex's radius set to the sleeve's own inner radius at its angle and depth less 1.5 mm, eased to its own above the cuff
    m5=g5.meshes[[m.name for m in g5.meshes].index(name)]
    P5=np.concatenate([acc(G5,p.attributes.POSITION) for p in m5.primitives if g5.materials[p.material].name=='meshy'])
    for s in 'rl':
        h,a=side_frame(J5,s); u=np.cross(a,[0,1,0]); u/=np.linalg.norm(u); w=np.cross(a,u)
        t5=(P5-h)@a; d5=P5-h-np.outer(t5,a); r5=np.linalg.norm(d5,axis=1); th5=np.arctan2(d5@w,d5@u)
        ring=(t5>-0.06)&(t5<0.004)&(r5<0.09)&(np.linalg.norm(P5-h,axis=1)<0.3)
        NB=24; tb=np.linspace(-0.06,0.004,9); inner=np.full((NB,len(tb)-1),np.nan)
        bi=((th5[ring]+np.pi)/(2*np.pi)*NB).astype(int)%NB; ti=np.clip(np.searchsorted(tb,t5[ring])-1,0,len(tb)-2)
        for b_,t_,r_ in zip(bi,ti,r5[ring]):
            if np.isnan(inner[b_,t_]) or r_<inner[b_,t_]: inner[b_,t_]=r_
        for k in range(inner.shape[1]):   # empty bins: the neighbours' value round the ring, then the next depth's
            col=inner[:,k]
            if np.isnan(col).all(): continue
            good=~np.isnan(col); idx=np.arange(NB)
            inner[:,k]=np.interp(idx,idx[good],col[good],period=NB)
        for k in range(inner.shape[1]-2,-1,-1):
            if np.isnan(inner[:,k]).all(): inner[:,k]=inner[:,k+1]
        t=(Pn-h)@a; dv=Pn-h-np.outer(t,a); r=np.linalg.norm(dv,axis=1); th=np.arctan2(dv@w,dv@u)
        sel=(np.linalg.norm(Pn-h,axis=1)<0.3)&(t<0.006)&(r>1e-4)
        b_=((th+np.pi)/(2*np.pi)*NB).astype(int)%NB; t_=np.clip(np.searchsorted(tb,t)-1,0,len(tb)-2)
        want=inner[b_,t_]-0.0015
        k=np.clip((0.006-t)/0.014,0,1); k=k*k*(3-2*k)
        want=np.minimum(want,r+0.002)   # never pushed out more than 2 mm (pushed 7 mm the wrist skin stretched pale; the two-sided sleeve hides the rest)
        newr=r+(want-r)*k
        ok=sel&~np.isnan(want)
        if MEASURE: print(name,s,'cuff inner r %.1f..%.1f mm, graft wrist r %.1f..%.1f -> %.1f..%.1f mm, moved %d'%(np.nanmin(inner)*1000,np.nanmax(inner)*1000,r[ok&(t<-0.004)].min()*1000,r[ok&(t<-0.004)].max()*1000,newr[ok&(t<-0.004)].min()*1000,newr[ok&(t<-0.004)].max()*1000,ok.sum()))
        if FIT_IN: Pn[ok]=h+np.outer(t[ok],a)+dv[ok]/r[ok,None]*newr[ok,None]
    new_meshes[name]=dict(P=Pn.astype(np.float32),N=Nn.astype(np.float32),UV=UV[used].copy(),UV1=UV1[used].copy(),
        J=np.array([[n5.index(n3[j]) for j in row] for row in J[used]],np.uint16),W=W[used].copy(),I=remap[tri].astype(np.uint32))
    if MEASURE: print(name,'graft verts',len(used),'tris',len(tri))
# drop v05's own hands (the skin primitive's triangles from the wrist on)
_sm=[m for m in g5.materials if m.name=='meshy'][0]; _im=g5.images[g5.textures[_sm.pbrMetallicRoughness.baseColorTexture.index].source]; _bv=g5.bufferViews[_im.bufferView]
SHIRT=np.asarray(Image.open(io.BytesIO(bytes(G5.blob[(_bv.byteOffset or 0):(_bv.byteOffset or 0)+_bv.byteLength]))).convert('RGB'),np.float64)
# a quiet patch of the shirt's dark check: 32 px blocks, dark red, the least varied
_bs=32; _h,_w=SHIRT.shape[0]//_bs,SHIRT.shape[1]//_bs; _blk=SHIRT[:_h*_bs,:_w*_bs].reshape(_h,_bs,_w,_bs,3)
_mu=_blk.mean((1,3)); _sd=_blk.std((1,3)).mean(-1)
_ok=(_mu[...,0]>45)&(_mu[...,0]<110)&(_mu[...,1]<_mu[...,0]*0.6)&(_mu[...,2]<_mu[...,0]*0.6)
_sd=np.where(_ok,_sd,1e9); _by,_bx=np.unravel_index(np.argmin(_sd),_sd.shape)
DARK_UV=np.array([(_bx+0.5)*_bs/SHIRT.shape[1],(_by+0.5)*_bs/SHIRT.shape[0]],np.float32)
print('dark check texel',np.round(_mu[_by,_bx]),'uv',DARK_UV)
for name in ['Body','Body_LOD1','Body_LOD2']:
    m5=g5.meshes[[m.name for m in g5.meshes].index(name)]
    for p in m5.primitives:
        P5=acc(G5,p.attributes.POSITION); I=G5.view(p.indices).reshape(-1,3); bad=np.zeros(len(I),bool)
        if g5.materials[p.material].name=='meshy':
            # (0.22.12) Meshy fused the forearm into the shirt: the cuff's rim and the stub inside it are shirt triangles
            # painted skin (a pale faceted band between the grafted wrist and the plaid); those within 6 cm of the hand
            UV5=acc(G5,p.attributes.TEXCOORD_0); uv=UV5[I].mean(1)
            c=SHIRT[np.clip((uv[:,1]%1)*SHIRT.shape[0],0,SHIRT.shape[0]-1).astype(int),np.clip((uv[:,0]%1)*SHIRT.shape[1],0,SHIRT.shape[1]-1).astype(int)]
            r_,g_,b_=c.T; sk=(r_>150)&(r_-b_>35)&(r_-b_<110)&(g_>b_)&(r_-g_>15)
            for s in 'rl':
                h,a=side_frame(J5,s); t=(P5-h)@a
                near=(t>-0.06)&(np.linalg.norm(P5-h,axis=1)<0.25)
                bad|=near[I].all(1)&sk
            # recoloured, not dropped (dropped, the cuff tore open): their corners read the shirt's dark check instead
            if MEASURE: print(name,'skin-painted shirt triangles recoloured',bad.sum())
            # only corners no plaid triangle shares (a shared corner smeared the whole atlas across the plaid's triangles)
            only=np.setdiff1d(np.unique(I[bad]),np.unique(I[~bad]))
            if MEASURE: print('  corners recoloured',len(only),'of',len(np.unique(I[bad])))
            if not MEASURE: UV5[only]=DARK_UV
            continue
        if g5.materials[p.material].name!='skin': continue
        for s in 'rl':
            h,a=side_frame(J5,s); t=(P5-h)@a; r=np.linalg.norm((P5-h)-np.outer(t,a),axis=1)
            hv=(t>-0.12)&(r<0.09)&(np.linalg.norm(P5-h,axis=1)<0.3)
            bad|=hv[I].all(1)
        if MEASURE: print(name,'v05 hand triangles dropped',bad.sum())
        T=I.copy(); T[bad]=T[bad][:,:1]
        if not MEASURE: G5.view(p.indices)[:]=T.reshape(-1)
# (0.22.12) the cuff widened round the natural forearm: Meshy's sleeve is 18-26 mm inside at the cuff, a real forearm
# 25-35 mm, so the forearm squeezed into it read as a thin stalk under a big wrist; every shirt vertex within 10 cm of
# the hand that lies inside the grafted forearm (per angle round the arm and depth) plus 3 mm goes out to it
for name in ['Body','Body_LOD1','Body_LOD2']:
    m5=g5.meshes[[m.name for m in g5.meshes].index(name)]; Pg=new_meshes[name]['P'].astype(np.float64)
    for p in m5.primitives:
        if g5.materials[p.material].name!='meshy': continue
        P5=acc(G5,p.attributes.POSITION); moved=0; most=0.0
        for s in 'rl':
            h,a=side_frame(J5,s); u=np.cross(a,[0,1,0]); u/=np.linalg.norm(u); w=np.cross(a,u)
            NB=24; tb=np.linspace(-0.10,0.012,15)
            tg=(Pg-h)@a; dg=Pg-h-np.outer(tg,a); rg=np.linalg.norm(dg,axis=1); thg=np.arctan2(dg@w,dg@u)
            sg=(tg>-0.10)&(tg<0.012)&(np.linalg.norm(Pg-h,axis=1)<0.3)
            R_=np.full((NB,len(tb)-1),np.nan)
            bi=((thg[sg]+np.pi)/(2*np.pi)*NB).astype(int)%NB; ti=np.clip(np.searchsorted(tb,tg[sg])-1,0,len(tb)-2)
            for b_,t_,r_ in zip(bi,ti,rg[sg]):
                if np.isnan(R_[b_,t_]) or r_>R_[b_,t_]: R_[b_,t_]=r_
            for k in range(R_.shape[1]):
                col=R_[:,k]
                if np.isnan(col).all(): continue
                good=~np.isnan(col); idx=np.arange(NB); R_[:,k]=np.interp(idx,idx[good],col[good],period=NB)
            t=(P5-h)@a; dv=P5-h-np.outer(t,a); r=np.linalg.norm(dv,axis=1); th=np.arctan2(dv@w,dv@u)
            sel=(t>-0.10)&(t<0.012)&(r<0.09)&(r>1e-4)&(np.linalg.norm(P5-h,axis=1)<0.3)
            b_=((th+np.pi)/(2*np.pi)*NB).astype(int)%NB; t_=np.clip(np.searchsorted(tb,t)-1,0,len(tb)-2)
            need=R_[b_,t_]+0.003
            ease=np.clip((t+0.10)/0.02,0,1)          # the last 2 cm deep in the sleeve blend back
            newr=np.where(r<need,r+(need-r)*ease,r)
            ok=sel&~np.isnan(need)&(newr>r)
            moved+=ok.sum(); most=max(most,float((newr-r)[ok].max()) if ok.any() else 0.0)
            if not MEASURE: P5[ok]=(h+np.outer(t[ok],a)+dv[ok]/r[ok,None]*newr[ok,None]).astype(P5.dtype)
        acc_=g5.accessors[p.attributes.POSITION]; acc_.min=[float(x) for x in P5.min(0)]; acc_.max=[float(x) for x in P5.max(0)]
        print(name,'sleeve vertices widened round the forearm',moved,'at most %.1f mm'%(most*1000))
# skin colour: v05's hand texels vs V0.3's
def img_of(G,tex):
    im=G.g.images[G.g.textures[tex].source]; bv=G.g.bufferViews[im.bufferView]
    return bytes(G.blob[(bv.byteOffset or 0):(bv.byteOffset or 0)+bv.byteLength])
def mean_at(img,uv):
    a=np.asarray(img.convert('RGB'),np.float64); hgt,wd=a.shape[:2]
    x=np.clip((uv[:,0]%1)*wd,0,wd-1).astype(int); y=np.clip((uv[:,1]%1)*hgt,0,hgt-1).astype(int); return a[y,x].mean(0)
skin5=[m for m in g5.materials if m.name=='skin'][0]; mat3=[m for m in g3.materials if m.name=='skin'][0]
img5=Image.open(io.BytesIO(img_of(G5,skin5.pbrMetallicRoughness.baseColorTexture.index)))
pm=[p for p in g5.meshes[0].primitives if g5.materials[p.material].name=='skin'][0]
P5=acc(G5,pm.attributes.POSITION); UV5=acc(G5,pm.attributes.TEXCOORD_0)
h,a=side_frame(J5,'r'); t=(P5-h)@a; sel=(t>0.02)&(np.linalg.norm(P5-h,axis=1)<0.25)
c5=mean_at(img5,UV5[sel])
img3=Image.open(io.BytesIO(img_of(G3,mat3.pbrMetallicRoughness.baseColorTexture.index))).convert('RGB')
c3=mean_at(img3,new_meshes['Body']['UV'])
gain=c5/c3; print('hand colour v05',np.round(c5),'v03',np.round(c3),'gain',np.round(gain,3))
if MEASURE: sys.exit()
arr=np.clip(np.asarray(img3,np.float64)*gain,0,255).astype(np.uint8); buf=io.BytesIO(); Image.fromarray(arr).save(buf,'JPEG',quality=92); base_bytes=buf.getvalue()
# ---- append to the v05 glb
base=bytes(G5.blob); blob=bytearray(base)
def add_view(data,target=None):
    while len(blob)%4: blob.append(0)
    off=len(blob); blob.extend(data); g5.bufferViews.append(pygltflib.BufferView(buffer=0,byteOffset=off,byteLength=len(data),target=target)); return len(g5.bufferViews)-1
def add_acc(arr,ctype,typ,target,minmax=False):
    v=add_view(np.ascontiguousarray(arr).tobytes(),target)
    a=pygltflib.Accessor(bufferView=v,componentType=ctype,count=len(arr),type=typ)
    if minmax: a.min=arr.min(0).tolist(); a.max=arr.max(0).tolist()
    g5.accessors.append(a); return len(g5.accessors)-1
def add_image(data,mime):
    v=add_view(data); g5.images.append(pygltflib.Image(bufferView=v,mimeType=mime)); g5.textures.append(pygltflib.Texture(source=len(g5.images)-1,sampler=g5.textures[0].sampler)); return len(g5.textures)-1
tb=add_image(base_bytes,'image/jpeg')
def copy_tex(ti):
    im=g3.images[g3.textures[ti].source]; return add_image(img_of(G3,ti),im.mimeType)
tn=copy_tex(mat3.normalTexture.index); tm=copy_tex(mat3.pbrMetallicRoughness.metallicRoughnessTexture.index)
mat=pygltflib.Material(name='skin_hands',pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(baseColorTexture=pygltflib.TextureInfo(index=tb),metallicRoughnessTexture=pygltflib.TextureInfo(index=tm),metallicFactor=0.0,roughnessFactor=mat3.pbrMetallicRoughness.roughnessFactor),normalTexture=pygltflib.NormalMaterialTexture(index=tn))
g5.materials.append(mat); mi=len(g5.materials)-1
body_node=[i for i,n in enumerate(g5.nodes) if n.name=='Body'][0]
parent=[i for i,n in enumerate(g5.nodes) if n.children and body_node in n.children]
for name,d in new_meshes.items():
    attrs=pygltflib.Attributes(POSITION=add_acc(d['P'],5126,'VEC3',34962,True),NORMAL=add_acc(d['N'],5126,'VEC3',34962),
        TEXCOORD_0=add_acc(d['UV'],5126,'VEC2',34962),TEXCOORD_1=add_acc(d['UV1'],5126,'VEC2',34962),
        JOINTS_0=add_acc(d['J'],5123,'VEC4',34962),WEIGHTS_0=add_acc(d['W'],5126,'VEC4',34962))
    ia=add_acc(d['I'].reshape(-1),5125,'SCALAR',34963)
    g5.meshes.append(pygltflib.Mesh(name=name.replace('Body','Hands'),primitives=[pygltflib.Primitive(attributes=attrs,indices=ia,material=mi)]))
    g5.nodes.append(pygltflib.Node(name=name.replace('Body','Hands'),mesh=len(g5.meshes)-1,skin=0))
    ni=len(g5.nodes)-1
    if parent: g5.nodes[parent[0]].children.append(ni)
    else: g5.scenes[g5.scene or 0].nodes.append(ni)
g5.buffers[0].byteLength=len(blob)
g5.set_binary_blob(bytes(blob)); g5.save_binary(OUT); print('saved',OUT,len(blob))

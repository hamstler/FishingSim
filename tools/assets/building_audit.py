import json,struct,subprocess,sys
from pathlib import Path
import numpy as np
rng=np.random.default_rng(42)
def check(path):
    with path.open('rb') as f:
        n=struct.unpack('<I',f.read(20)[12:16])[0]
        g=json.loads(f.read(n))
        def data(i):
            v=g['bufferViews'][i]
            f.seek(n+28+v.get('byteOffset',0))
            return f.read(v['byteLength'])
        def attr(i):
            a=g['accessors'][i]
            return np.frombuffer(data(a['bufferView']),{5126:'f4',5125:'u4',5123:'u2'}[a['componentType']]).reshape(a['count'],-1)
        p=g['meshes'][0]['primitives'][0]
        a=p['attributes']
        pos=attr(a['POSITION']);uv=attr(a['TEXCOORD_0']);norm=attr(a['NORMAL'])
        idx=attr(p['indices']).reshape(-1,3)
        # Compare neighbouring samples on the same vertex across atlas islands.
        _,rev=np.unique(pos,axis=0,return_inverse=True)
        rev=rev.ravel()
        order=np.argsort(rev)
        j=order[:-1][np.diff(rev[order])==0]
        i=order[1:][np.diff(rev[order])==0]
        ok=np.linalg.norm(uv[i]-uv[j],axis=1)>.01
        i,j=i[ok],j[ok]
        k=g['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']
        image=g['images'][g['textures'][k]['source']]
        raw=subprocess.check_output([sys.argv[2],'-loglevel','error','-i','pipe:0','-vf','scale=2048:2048','-f','rawvideo','-pix_fmt','rgb24','-'],input=data(image['bufferView']))
        rgb=np.frombuffer(raw,'u1').reshape(2048,2048,3)
        u,v=(uv.T*2048).astype(int).clip(0,2047)
        def delta(arr):return abs(arr[i].astype(float)-arr[j]).mean()
        print(path.parent.name,path.stem,len(idx),len(i),'RGB seam %.1f flipV %.1f normal %.3f'%(delta(rgb[v,u]),delta(rgb[2047-v,u]),delta(norm)),flush=True)
for category in ['buildings_lod','buildings']:
    for path in sorted((Path(sys.argv[1])/category).glob('*.glb')):check(path)

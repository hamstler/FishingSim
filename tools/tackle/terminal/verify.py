import csv,json,hashlib,zipfile,struct,sys
from pathlib import Path

def check(folder):
    specs=json.loads((folder/'cad.json').read_text(encoding='utf8'))
    hashes=set()
    worst=0
    with zipfile.ZipFile(folder/'step.zip') as cad,zipfile.ZipFile(folder/'glb.zip') as meshes:
        if len(cad.namelist())!=len(specs) or len(meshes.namelist())!=len(specs): raise ValueError(folder)
        for row in specs:
            key=row['id']
            row['model']=key+'.glb'
            row['cad']=key+'.step'
            if b'END-ISO-10303-21;' not in cad.read(row['cad']): raise ValueError(key)
            raw=meshes.read(row['model'])
            magic,version,size,n,kind=struct.unpack_from('<4sIII4s',raw)
            if (magic,version,size,kind)!=(b'glTF',2,len(raw),b'JSON'): raise ValueError(key)
            g=json.loads(raw[20:20+n])
            if len(g['meshes'])!=1 or not g['materials']: raise ValueError(key)
            prim=g['meshes'][0]['primitives']
            pos=[g['accessors'][p['attributes']['POSITION']] for p in prim]
            dims=[1000*(max(p['max'][i] for p in pos)-min(p['min'][i] for p in pos)) for i in (0,2,1)]
            err=max(abs(x-y) for x,y in zip(dims,row['cad_mm']))
            worst=max(err,worst)
            if not (min(dims)>0 and err<.25): raise ValueError((key,dims,row['cad_mm']))
            h=hashlib.sha256()
            for a in pos:
                view=g['bufferViews'][a['bufferView']]
                start=28+n+view.get('byteOffset',0)
                h.update(raw[start:start+view['byteLength']])
            if h.digest() in hashes: raise ValueError('duplicate geometry '+key)
            hashes.add(h.digest())
            row.pop('parts')
            row['triangles']=sum(g['accessors'][p['indices']]['count']//3 for p in prim)
    (folder/'catalog.json').write_text(json.dumps(specs,ensure_ascii=False,indent=2),encoding='utf8')
    with (folder/'catalog.csv').open('w',newline='',encoding='utf-8-sig') as f:
        out=csv.DictWriter(f,[k for k in specs[0] if k!='cad_mm'],delimiter=';',extrasaction='ignore')
        out.writeheader()
        for row in specs:out.writerow({k:str(v).replace('.',',') if isinstance(v,float) else v for k,v in row.items()})
    print('PASS',folder.name,len(hashes),'max deviation mm',round(worst,5),flush=True)

if __name__=='__main__':
    for name in sys.argv[1:]: check(Path(name))

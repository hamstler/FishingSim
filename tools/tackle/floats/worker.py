"""Fishfold float factory. One independent output directory per worker shard."""
import argparse,csv,hashlib,json,os,struct,subprocess,sys
from pathlib import Path
from catalog import specs

HERE=Path(__file__).resolve().parent
def check(folder, rows):
    hashes=set()
    for row in rows:
        key=row["id"]
        raw=(folder/(key+'.glb')).read_bytes()
        magic,version,size,n,kind=struct.unpack_from('<4sIII4s',raw)
        if (magic,version,size,kind)!=(b'glTF',2,len(raw),b'JSON'): raise ValueError(key)
        gltf=json.loads(raw[20:20+n])
        if len(gltf['meshes'])!=1 or len(gltf['materials'])<5: raise ValueError(key)
        pos=[gltf['accessors'][p['attributes']['POSITION']] for p in gltf['meshes'][0]['primitives']]
        length=(max(p['max'][1] for p in pos)-min(p['min'][1] for p in pos))*1000
        if abs(length-row['length_mm'])>.01: raise ValueError((key,length,row['length_mm']))
        hashes.add(hashlib.sha256(raw[28+n:]).digest())
        if abs(row['volume_mm3']/1000-row['displacement_g'])>.0001: raise ValueError(key)
        row.update(model=key+'.glb',cad=key+'.step')
    for field in ('id','mass_g','shot_g','displacement_g','purpose'):
        if len({r[field] for r in rows})!=len(rows): raise ValueError(field)
    if len(hashes)!=len(rows): raise ValueError("Duplicate mesh data")
    (folder/'catalog.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
    fields=[key for key in rows[0] if key not in ('profile','eyes')]
    with (folder/'catalog.csv').open('w',newline='',encoding='utf-8-sig') as f:
        out=csv.DictWriter(f,fields,delimiter=';',extrasaction='ignore')
        out.writeheader()
        for r in rows: out.writerow({k:str(v).replace('.',',') if isinstance(v,float) else v for k,v in r.items()})

def run():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=HERE.parents[2]/'build'/'float_factory')
    ap.add_argument('--first',type=int,default=1)
    ap.add_argument('--count',type=int,default=200)
    ap.add_argument('--preview',action='store_true')
    ap.add_argument('--freecad',type=Path,default=Path.home()/'AppData/Local/Programs/FreeCAD 26.3/bin/python.exe')
    ap.add_argument('--blender',type=Path,default=Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'))
    args=ap.parse_args()
    if args.first<1 or args.count<1 or args.first+args.count>201: ap.error("ID 1..200")
    for exe in (args.freecad,args.blender):
        if not exe.is_file(): ap.error(str(exe))
    folder=args.out.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    if any(folder.iterdir()): ap.error(f"Choose an empty --out folder: {folder}")
    rows=list(specs())[args.first-1:args.first-1+args.count]
    (folder/'specs.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    for label,cmd in [
        ('cad',[args.freecad,HERE/'cad.py',folder]),
        ('blender',[args.blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
                   '--python',HERE/'mesh.py','--',folder]+(['--preview'] if args.preview else []))]:
        print(label,len(rows),folder,flush=True)
        with (folder/(label+'.log')).open('wb') as log:
            subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
    result=json.loads((folder/'cad.json').read_text(encoding='utf8'))
    if [r['id'] for r in result]!=[r['id'] for r in rows]: raise ValueError("CAD output mismatch")
    check(folder,result)
    print("PASS",len(result),flush=True)

if __name__=='__main__': run()

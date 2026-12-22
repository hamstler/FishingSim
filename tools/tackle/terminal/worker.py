import argparse,json,subprocess,sys,zipfile,hashlib
from pathlib import Path
from catalog import item,KINDS
here=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--out',required=True,type=Path)
ap.add_argument('--category',choices=KINDS,nargs='+',default=KINDS)
ap.add_argument('--first',type=int,default=1)
ap.add_argument('--count',type=int,default=1000)
ap.add_argument('--stage',choices=['cad','mesh','all'],default='all')
ap.add_argument('--freecad',type=Path,default=Path.home()/'AppData/Local/Programs/FreeCAD 26.3/bin/python.exe')
ap.add_argument('--blender',type=Path,default=Path('C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'))
args=ap.parse_args()
if args.first<1 or args.count<1 or args.first+args.count>1001: ap.error('IDs 1..1000')
root=args.out.resolve()
dirs=[]
for category in args.category:
    folder=root/category
    folder.mkdir(parents=True,exist_ok=True)
    rows=[item(category,i) for i in range(args.first,args.first+args.count)]
    for key in ('name','id','parts'):
        if len({str(r[key]) for r in rows})!=len(rows): raise ValueError((category,key))
    if args.stage!='mesh':
        if any(folder.iterdir()): ap.error(f'Use empty directory: {folder}')
        (folder/'input.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    elif json.loads((folder/'input.json').read_text(encoding='utf8'))!=json.loads(json.dumps(rows)):
        ap.error('Different CAD batch')
    dirs.append(folder)
def run(name,cmd):
    print(name,flush=True)
    with (root/(name+'.log')).open('wb') as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
if args.stage!='mesh':
    run('cad_'+args.category[0],[args.freecad,here/'cad.py',*dirs])
if args.stage!='cad':
    from verify import check
    for folder in dirs:
        if (folder/'glb.zip').exists(): ap.error(f'Already exported: {folder}')
        run(folder.name,[args.blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
                         '--python',here/'mesh.py','--',folder])
        check(folder)
print('PASS',args.count*len(dirs),args.stage)

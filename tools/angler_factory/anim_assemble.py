"""The V0.6 candidate from the best version of each clip: frames and meta taken from each clip's best round
(best_clips.json from best.py), joined into OUT/frames.npz, clips.json and the glb as anim_build writes them.
Usage: assemble.py SPEC BEST.json OUT"""
import sys, os, json, shutil, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_build as ab
spec_p, best_p, out = sys.argv[1:4]
spec = json.load(open(spec_p, encoding='utf-8'))
best = json.load(open(best_p, encoding='utf-8'))['best']
B = 'X:/Gra/angler-factory-builds'
os.makedirs(out, exist_ok=True)
last = max((v['round'] for v in best.values()), key=lambda r: int(''.join(c for c in r[5:] if c.isdigit()) or 0))
shutil.copy(os.path.join(B, last, 'grips.npz'), os.path.join(out, 'grips.npz'))
b = ab.Builder(spec, out, False)
baked, metas, arr, src = {}, {}, {}, {}
info = None
for n in spec['clips']:
    if n not in best:
        continue
    r = best[n]['round']
    with np.load(os.path.join(B, r, 'frames.npz')) as z:
        fr = {k.split('|', 1)[1]: z[k] for k in z.files if k.startswith(n + '|')}
    ci = json.load(open(os.path.join(B, r, 'clips.json'), encoding='utf-8'))
    info = info or ci
    meta = ci['clips'][n]
    baked[n] = (fr, meta)
    metas[n] = meta
    src[n] = r
    for k, v in fr.items():
        arr[f'{n}|{k}'] = v
np.savez_compressed(os.path.join(out, 'frames.npz'), **arr)
info = dict(info)
info['clips'] = metas
info['assembled_from'] = src
json.dump(info, open(os.path.join(out, 'clips.json'), 'w'), indent=1, default=float)
ab.write_glb(b, baked, os.path.join(out, spec['id'] + '.glb'))
print('[assemble]', len(baked), 'clips ->', out, src)

"""The best version of each clip over rounds: least QA FAIL, a tie broken by Codex's elbow-motion score.
Usage: best.py OUT.md OUT.json round [round ...]   (round = v06rNN under X:/Gra/angler-factory-builds)"""
import json, re, sys, os, collections
B = 'X:/Gra/angler-factory-builds'
out_md, out_js, rounds = sys.argv[1], sys.argv[2], sys.argv[3:]
fails, codex = {}, {}
for r in rounds:
    q = os.path.join(B, r, 'anim_qa.json')
    if not os.path.exists(q):
        continue
    js = json.load(open(q, encoding='utf-8'))
    clips = json.load(open(os.path.join(B, r, 'clips.json'), encoding='utf-8'))
    names = list(clips.get('clips', clips).keys())
    c = collections.Counter(f.split(':')[0] for f in js['fails'])
    fails[r] = {n: c.get(n, 0) for n in names}
    m = os.path.join(B, 'stills', r.replace('v06', '') + '_motion.out')
    sc = {}
    if os.path.exists(m):
        for clip, v in re.findall(r'([a-z_0-9]+)\s*[—–-]\s*ruch łokcia (\d+)/10', open(m, encoding='utf-8').read()):
            sc[clip] = int(v)
    codex[r] = sc
allc = sorted({n for r in fails for n in fails[r]})
best = {}
for n in allc:
    cand = [(fails[r][n], -(codex[r].get(n) or 0), -rounds.index(r), r) for r in fails if n in fails[r]]
    cand.sort()
    best[n] = dict(round=cand[0][3], fails=cand[0][0], codex=-cand[0][1] or None)
json.dump(dict(best=best, fails=fails, codex=codex), open(out_js, 'w', encoding='utf-8'), indent=1)
rs = [r for r in rounds if r in fails]
L = ['# Najlepsza wersja każdego klipu (min FAIL, przy remisie wyższy Codex „ruch łokcia”, potem nowsza runda)', '',
     '| klip | ' + ' | '.join(rs) + ' | najlepsza |', '|---|' + '---|' * (len(rs) + 1)]
for n in allc:
    row = []
    for r in rs:
        v = fails[r].get(n)
        s = '' if v is None else str(v)
        if codex[r].get(n):
            s += f' ({codex[r][n]})'
        row.append(s)
    b = best[n]
    L.append(f'| {n} | ' + ' | '.join(row) + f" | **{b['round']}**: {b['fails']}" + (f" ({b['codex']})" if b['codex'] else '') + ' |')
tot = sum(b['fails'] for b in best.values())
L += ['', f'Kandydat złożony z najlepszych wersji: **{tot} FAIL** (w nawiasach ocena Codexa „ruch łokcia”, gdy była).']
for r in rs:
    L.append(f'- {r}: {sum(fails[r].values())} FAIL')
open(out_md, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('\n'.join(L))

"""The best version of each clip over rounds.
A round given as v06rNN:gMM carries Codex's game review (check_gMM/turn/codex_*/codex_answer.md): the clip's score is
the lowest over its stills of the pose's score and the right and left hand's (group D); the best version is then the
highest score, a tie broken by fewer QA FAIL, then the newer round (the coordinator, 2026-12-12: a clip Codex rates
best stays in the candidate even when its round is worse elsewhere). Without a game review: least QA FAIL, a tie
broken by Codex's elbow-motion score.
Usage: best.py OUT.md OUT.json round[:gNN] [round[:gNN] ...]   (round = v06rNN under X:/Gra/angler-factory-builds)"""
import json, re, sys, os, collections, glob
B = 'X:/Gra/angler-factory-builds'
out_md, out_js, args = sys.argv[1], sys.argv[2], sys.argv[3:]
rounds = [a.split(':')[0] for a in args]
games = {a.split(':')[0]: a.split(':')[1] for a in args if ':' in a}
STILLS = {'01': 'hold_idle', '02': 'cast_prep', '03': 'cast_overhead_p70', '04': 'cast_overhead_p70',
          '05': 'cast_overhead_p70', '05b': 'cast_overhead_p70', '06': 'bail_close_crank', '07': 'reel_loop',
          '08': 'strike', '09': 'fight_hold', '10': 'fight_pump', '11': 'land_hand', '12': 'drag_tighten',
          '13': 'drag_loosen'}


def answer_scores(a):
    """{(still, item): score} of one Codex answer; item = pose, Prawa or Lewa."""
    out, cur = {}, None
    for line in open(a, encoding='utf-8'):
        h = re.match(r'#+ +(\d\d[b]?)\b.*?(?:(\d+)/10)?\s*$', line)
        if h and h.group(1) in STILLS:
            cur = h.group(1)
            if h.group(2):
                out[(cur, 'pose')] = int(h.group(2))
            continue
        if line.startswith('#'):
            cur = None
        m = re.search(r'\*\*(Prawa|Lewa)\s*·?\s*(\d+)/10', line)
        if m and cur:
            out[(cur, m.group(1))] = int(m.group(2))
    return out


def game_scores(g):
    """{clip: lowest score over its stills' items} from Codex's answers on game g (e.g. g62); a group asked several
    times (codex_answer_<k>.md, the same pictures) gives each item its median over the runs (Codex's scores of one
    picture wander by up to 3 points: the coordinator, 2026-12-12)."""
    import statistics
    t = os.path.join(B, 'check_' + g, 'turn')
    if not os.path.isdir(t):
        return {}
    items = {}
    for d in os.listdir(t):
        runs = sorted(glob.glob(os.path.join(t, d, 'codex_answer_*.md'))) or glob.glob(os.path.join(t, d, 'codex_answer.md'))
        per = collections.defaultdict(list)
        for a in runs:
            for k, v in answer_scores(a).items():
                per[k].append(v)
        for k, v in per.items():
            items[k] = statistics.median(v)
    sc = collections.defaultdict(list)
    for (st, _), v in items.items():
        sc[STILLS[st]].append(v)
    return {k: min(v) for k, v in sc.items()}


FAIL_SLACK = 2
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
    codex[r] = game_scores(games[r]) if r in games else sc
allc = sorted({n for r in fails for n in fails[r]})
best = {}
for n in allc:
    if games:
        cand = [(-(codex[r].get(n) or 0), fails[r][n], -rounds.index(r), r) for r in fails if n in fails[r]]
        cand = [(f, c, i, r) for c, f, i, r in cand]
        # a higher score wins only within FAIL_SLACK more QA failures than the clip's fewest (a one-point
        # Codex gain does not buy a hand in the reel)
        lo = min(c[0] for c in cand)
        cand = [c for c in cand if c[0] <= lo + FAIL_SLACK]
        cand.sort(key=lambda x: (x[1], x[0], x[2]))
    else:
        cand = [(fails[r][n], -(codex[r].get(n) or 0), -rounds.index(r), r) for r in fails if n in fails[r]]
        cand.sort()
    best[n] = dict(round=cand[0][3], fails=cand[0][0], codex=-cand[0][1] or None)
json.dump(dict(best=best, fails=fails, codex=codex), open(out_js, 'w', encoding='utf-8'), indent=1)
rs = [r for r in rounds if r in fails]
L = ['# Najlepsza wersja każdego klipu (' + ('najwyższa ocena Codexa z gry (najniższa z pozy i obu dłoni) wśród wersji o najwyżej 2 FAIL więcej od najlepszej, przy remisie min FAIL, potem nowsza runda'
     if games else 'min FAIL, przy remisie wyższy Codex „ruch łokcia”, potem nowsza runda') + ')', '',
     '| klip | ' + ' | '.join(r + (' / ' + games[r] if r in games else '') for r in rs) + ' | najlepsza |', '|---|' + '---|' * (len(rs) + 1)]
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
L += ['', f'Kandydat złożony z najlepszych wersji: **{tot} FAIL** (w nawiasach ocena Codexa, gdy była).']
for r in rs:
    L.append(f'- {r}: {sum(fails[r].values())} FAIL')
open(out_md, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('\n'.join(L))

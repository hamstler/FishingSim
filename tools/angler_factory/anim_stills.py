"""Project Precision, the clip factory's pose stills with no Unity (numpy z-buffer, flat Lambert, depth outlines).

The game turnaround's 14 moments (the same clip times as unity/Assets/Scripts/Game/Smoke.Angler.cs, FISHSIM_ANGLER_TURN)
from a built OUT dir's frames.npz: each pose from 8 sides round the figure plus both hands close up, with the rod (bent)
and the reel (rotor, bail, crank, drag at that frame). ~30 s for all 14 against ~10 min for a game round, so poses are
reviewed on these stills first (the user's workflow, 2026-12-11) and the game round only confirms an accepted set.

    python -I tools/angler_factory/anim_stills.py SPEC OUT OUTDIR [--only 01,08] [--jobs 6] [--shots]
    python -I tools/angler_factory/anim_stills.py SPEC OUT OUTDIR --motion OUT/anim_qa.json [--half 8]

Default: one sheet per pose (8 body views + 4 hand views). --shots writes the game smoke's file names (body every 45 deg,
hands from the right and left front), so turn_review-style sheets and the Codex review read them unchanged. --motion
draws each clip's motion strip (every second frame round its worst elbow moment, front and side, the arm's chain marked)
for the anatomy rules' Codex review (docs/FishingEquipmentFactory/ANATOMIA_REGULY_RUCHU.md, H).
"""
import sys, os, json, argparse, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anim_core as ac
import see_qa
from anim_build import resolve
from PIL import Image, ImageDraw, ImageFont
try:
    FONT = ImageFont.truetype('C:/Windows/Fonts/arial.ttf' if os.name == 'nt' else 'DejaVuSans.ttf', 15)
except OSError:                 # no TrueType font: the default bitmap one (Polish letters may show as boxes)
    FONT = ImageFont.load_default()

POSES = [("01_trzymanie", "hold_idle", 0.5, None), ("02_przygotowanie_rzutu", "cast_prep", 0.8, None),
         ("03_zamach_w_tyl", "cast_overhead_p70", 0.5, "back"), ("04_wypuszczenie", "cast_overhead_p70", 0.5, "release"),
         ("05_wymach", "cast_overhead_p70", 0.0, "reach"), ("05b_koniec_rzutu", "cast_overhead_p70", 0.97, None),
         ("06_zamkniecie_kablaka", "bail_close_crank", 0.5, None), ("07_zwijanie", "reel_loop", 0.25, None),
         ("08_zaciecie", "strike", 0.5, "pump"), ("09_hol_trzymanie", "fight_hold", 0.5, None),
         ("10_hol_pompowanie", "fight_pump", 0.5, "pump"), ("11_ladowanie_ryby", "land_hand", 0.6, "grab"),
         ("12_hamulec_dokrecanie", "drag_tighten", 0.5, "drag_turned"),
         ("13_hamulec_luzowanie", "drag_loosen", 0.5, "drag_turned")]
COL = {"Body": (0.86, 0.66, 0.55), "Shirt": (0.55, 0.22, 0.18), "Trousers": (0.28, 0.27, 0.26), "Vest": (0.47, 0.45, 0.3),
       "Boots": (0.3, 0.2, 0.13), "Hat": (0.42, 0.36, 0.26)}
FWD = np.array([0.0, 0.0, 1.0])
RIGHT = np.array([-1.0, 0.0, 0.0])      # the figure faces +Z; his right is -X


def load(spec_path, build):
    spec = json.load(open(spec_path, encoding='utf-8'))
    rig = ac.Rig(resolve(spec['skeleton']))
    rod = ac.Rod(resolve(spec['rod']['glb']), resolve(spec['rod'].get('json', '')))
    reel = ac.Reel(resolve(spec['reel']['glb']), spec['reel'].get('level', 'L1'))
    meta = json.load(open(os.path.join(build, 'clips.json'), encoding='utf-8'))['clips']
    return spec, rig, rod, reel, meta


def pick_frame(spec, rig, fr, meta, clip, u, mark):
    n = len(fr['local'])
    fps = meta[clip].get('fps', 30)
    L = meta[clip]['length']
    ev = meta[clip].get('events', {})
    if mark == 'back':
        t = spec['cast']['back_seconds'] + spec['cast']['pause']
    elif mark == 'pump':
        pitch = [float(np.degrees(np.arcsin(np.clip(M[1, 1], -1, 1)))) for M in fr['Mrod']]
        return int(np.argmax(pitch))
    elif mark == 'reach':
        f0 = int(round(ev['release'] * fps))
        best, bf = -1e9, n - 1
        for f in range(f0, n):
            W = rig.world([m.astype(np.float64) for m in fr['local'][f]])
            z = W[rig.index['hand_r']][2, 3]
            if z > best:
                best, bf = z, f
        return bf
    elif mark in ev:
        t = ev[mark]
    else:
        t = u * L
    return int(np.clip(round(t * fps), 0, n - 1))


def scene(spec, rig, rod, reel, fr, f):
    W = rig.world([m.astype(np.float64) for m in fr['local'][f]])
    tris, cols = [], []
    for m in rig.meshes:
        if m['name'] not in COL:
            continue
        P, _ = rig.skin(W, m)
        F = np.asarray(m['I']).reshape(-1, 3)
        tris.append(P[F]); cols.append(np.tile(COL[m['name']], (len(F), 1)))
    Mr = fr['Mrod'][f].astype(np.float64)
    segs = rod.seg_frames(fr['bend'][f])
    for name, (V, F, sg) in rod.parts.items():
        M = Mr @ (segs[sg] if sg >= 0 else np.eye(4))
        Vw = V @ M[:3, :3].T + M[:3, 3]
        c = (0.62, 0.45, 0.28) if ('ork' in name or 'Grip' in name) else (0.2, 0.2, 0.22)
        tris.append(Vw[F]); cols.append(np.tile(c, (len(F), 1)))
    rir = reel.place_on(rod.points['ReelMount'])
    pf = reel.part_frames(float(fr['theta'][f]), float(fr['bail'][f]), float(fr['drag'][f]), float(fr['slip'][f]))
    for k, (V, F, g) in reel.parts.items():
        kk = k.split('_')[0]
        M = Mr @ rir @ (pf[kk] if kk in pf else pf[g])
        Vw = V @ M[:3, :3].T + M[:3, 3]
        c = (0.6, 0.35, 0.2) if 'Spool' in k else ((0.75, 0.75, 0.78) if 'Bail' in k or 'Knob' in k else (0.3, 0.31, 0.36))
        tris.append(Vw[F]); cols.append(np.tile(c, (len(F), 1)))
    return W, np.concatenate(tris), np.concatenate(cols)


def view(allT, cols, centre, cam_dir, px, w, h, label, marks=None):
    """marks: [(points (k, 3), colour)] drawn over the picture, a polyline through the points and a dot at each (the
    shoulder-elbow-wrist chain of the motion strips)."""
    v = ac.unit(np.asarray(cam_dir, float))            # the direction the camera looks along
    up0 = np.array([0.0, 1.0, 0.0])
    r = ac.unit(np.cross(v, up0)); u = np.cross(r, v)
    Q = allT - centre
    T = np.stack([Q @ r / px + w / 2, -(Q @ u) / px + h / 2, Q @ v], -1)
    # only the triangles on screen (a close-up's off-screen body triangles span thousands of pixels each)
    keep = np.where((T[:, :, 0].max(1) >= 0) & (T[:, :, 0].min(1) < w) & (T[:, :, 1].max(1) >= 0) & (T[:, :, 1].min(1) < h))[0]
    zb, ib_k = see_qa.raster(T[keep], w, h)
    ib = np.where(ib_k >= 0, keep[np.maximum(ib_k, 0)], -1)
    n = np.cross(allT[:, 1] - allT[:, 0], allT[:, 2] - allT[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    L = ac.unit(-v + 0.7 * u + 0.3 * r)
    lam = 0.3 + 0.7 * np.abs(n @ L)
    img = np.full((w * h, 3), 232.0)
    hit = ib >= 0
    img[hit] = cols[ib[hit]] * lam[ib[hit], None] * 255
    # outline where depth jumps (silhouettes and overlaps read like a drawing)
    z = zb.reshape(h, w)
    zf = np.where(np.isfinite(z), z, 1e3)
    edge = np.zeros((h, w), bool)
    edge[:, 1:] |= np.abs(np.diff(zf, axis=1)) > 0.03
    edge[1:, :] |= np.abs(np.diff(zf, axis=0)) > 0.03
    im = img.reshape(h, w, 3)
    im[edge] *= 0.35
    out = Image.fromarray(im.clip(0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(out)
    for pts, colour in (marks or []):
        Qm = np.asarray(pts, float) - centre
        xy = [(float(q @ r / px + w / 2), float(-(q @ u) / px + h / 2)) for q in Qm]
        if len(xy) > 1:
            dr.line(xy, fill=colour, width=2)
        for x_, y_ in xy:
            dr.ellipse([x_ - 3, y_ - 3, x_ + 3, y_ + 3], fill=colour)
    if label:
        dr.text((5, 4), label, fill=(0, 0, 0), font=FONT)
    return out


def strip(args):
    """The motion strip of one clip for the Codex review (the anatomy rules' H): every second frame round its worst
    elbow moment (anim_qa.json's motion.worst_elbow), from the front and from the elbow's side, the shoulder-elbow-
    wrist chain of that arm drawn in red over the figure (the other arm in blue)."""
    spec_path, build, outdir, clip, f0, side, what, half = args
    spec, rig, rod, reel, meta = load(spec_path, build)
    d = np.load(os.path.join(build, 'frames.npz'))
    fr = {k.split('|')[1]: d[k] for k in d.files if k.startswith(clip + '|')}
    n = len(fr['local'])
    fps = meta[clip].get('fps', 30)
    loop = meta[clip].get('loop', False)
    frames = [f0 + k for k in range(-half, half + 1, 2)]
    frames = [f % n for f in frames] if loop else sorted({int(np.clip(f, 0, n - 1)) for f in frames})
    W0 = rig.world([m.astype(np.float64) for m in fr['local'][f0]])
    ix = rig.index
    fast = clip.startswith(('cast_overhead', 'cast_side', 'strike'))
    px = 0.0042 if fast else 0.0027
    cen = 0.5 * (W0[ix[f'upperarm_{side}']][:3, 3] + W0[ix[f'hand_{side}']][:3, 3])
    if fast:
        cen = W0[ix['spine_03']][:3, 3] + np.array([0.0, 0.1, 0.1])
    sgn = 1.0 if side == 'r' else -1.0
    cams = (('przód', FWD), ('bok' if side == 'r' else 'bok', RIGHT * sgn))
    tw, th = 230, 300
    sheet = Image.new('RGB', (tw * len(frames), th * 2 + 30), (255, 255, 255))
    for i, f in enumerate(frames):
        W, allT, cols = scene(spec, rig, rod, reel, fr, f)
        ch = {s_: [W[ix[f'upperarm_{s_}']][:3, 3], W[ix[f'lowerarm_{s_}']][:3, 3], W[ix[f'hand_{s_}']][:3, 3]]
              for s_ in 'rl'}
        other = 'l' if side == 'r' else 'r'
        for j, (lab, cam) in enumerate(cams):
            im_ = view(allT, cols, cen, -cam, px, tw, th, f"{'>> ' if f == f0 else ''}k {f} {f / fps:.2f} s",
                       marks=[(ch[other], (40, 90, 220)), (ch[side], (220, 20, 20))])
            sheet.paste(im_, (i * tw, 30 + j * th))
    arm = 'prawy' if side == 'r' else 'lewy'
    ImageDraw.Draw(sheet).text(
        (6, 6), f"{clip}: łokieć {arm} (czerwony: bark-łokieć-nadgarstek), co 2 klatki ({fps} kl/s) wokół klatki {f0} "
        f"({what}); rząd 1 z przodu, rząd 2 z boku {'prawego' if side == 'r' else 'lewego'}", fill=(0, 0, 0), font=FONT)
    p = os.path.join(outdir, f"ruch_{clip}.jpg")
    sheet.save(p, quality=86)
    return f"{clip}: frames {frames[0]}..{frames[-1]} -> {p}"


def one(args):
    spec_path, build, outdir, shots, name, clip, u, mark = args
    spec, rig, rod, reel, meta = load(spec_path, build)
    d = np.load(os.path.join(build, 'frames.npz'))
    fr = {k.split('|')[1]: d[k] for k in d.files if k.startswith(clip + '|')}
    f = pick_frame(spec, rig, fr, meta, clip, u, mark)
    W, allT, cols = scene(spec, rig, rod, reel, fr, f)
    t = f / meta[clip].get('fps', 30)
    aim = np.array([0.0, 1.0, 0.0]) + FWD * 0.25
    if shots:
        # the game turnaround's files (angler_turn_<pose>_<angle>.png, _dlon_prawa/_dlon_lewa.png) for turn_review.py
        for ang in range(0, 360, 45):
            a = np.radians(ang)
            cam = FWD * np.cos(a) + RIGHT * np.sin(a)
            view(allT, cols, aim + np.array([0, -0.05, 0]), -cam, 0.0034, 1000, 680, "").save(
                os.path.join(outdir, f"angler_turn_{name}_{ang}.png"))
        for side, lab, sgn in (('r', 'prawa', 1.0), ('l', 'lewa', -1.0)):
            c = W[rig.index[f'hand_{side}']][:3, 3]
            mid = W[rig.index[f'middle_01_{side}']][:3, 3]
            cam = ac.unit(FWD + sgn * RIGHT * 0.9 + np.array([0, 0.25, 0]))
            view(allT, cols, 0.4 * c + 0.6 * mid, -cam, 0.00032, 760, 428, "").save(
                os.path.join(outdir, f"angler_turn_{name}_dlon_{lab}.png"))
        return f"{name}: {clip} f{f} ({t:.2f} s) -> shots"
    tiles = []
    for ang in range(0, 360, 45):
        a = np.radians(ang)
        cam = FWD * np.cos(a) + RIGHT * np.sin(a)
        tiles.append(view(allT, cols, aim + np.array([0, -0.05, 0]), -cam, 0.0055, 300, 420, f"{ang} deg"))
    hands = []
    for side, lab in (('r', 'prawa'), ('l', 'lewa')):
        c = W[rig.index[f'hand_{side}']][:3, 3]
        mid = W[rig.index[f'middle_01_{side}']][:3, 3]
        cen = 0.4 * c + 0.6 * mid
        for nm, cam in (('z prawego przodu', ac.unit(FWD + RIGHT * 0.9 + np.array([0, 0.25, 0]))),
                        ('z lewego przodu', ac.unit(FWD - RIGHT * 0.9 + np.array([0, 0.25, 0])))):
            hands.append(view(allT, cols, cen, -cam, 0.00045, 360, 360, f"{lab} dłoń {nm}"))
    sheet = Image.new('RGB', (300 * 4 + 360 * 2, max(420 * 2, 360 * 2) + 26), (255, 255, 255))
    for i, im_ in enumerate(tiles):
        sheet.paste(im_, ((i % 4) * 300, 26 + (i // 4) * 420))
    for i, im_ in enumerate(hands):
        sheet.paste(im_, (1200 + (i % 2) * 360, 26 + (i // 2) * 360))
    ImageDraw.Draw(sheet).text((6, 6), f"{name}: {clip} klatka {f} ({t:.2f} s)   kąt 0 = przed nim, 90 = jego prawa, 180 = za nim, 270 = jego lewa", fill=(0, 0, 0), font=FONT)
    p = os.path.join(outdir, f"{name}.jpg")
    sheet.save(p, quality=88)
    return f"{name}: {clip} f{f} ({t:.2f} s) -> {p}"


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('spec'); ap.add_argument('build'); ap.add_argument('out')
    ap.add_argument('--only', default='')
    ap.add_argument('--jobs', type=int, default=14)
    ap.add_argument('--shots', action='store_true')
    ap.add_argument('--motion', default='', help="anim_qa.json: the motion strips round each clip's worst elbow moment")
    ap.add_argument('--half', type=int, default=8, help='frames either side of the worst moment')
    a = ap.parse_args()
    ac.memory_guard(what="anim_stills")
    os.makedirs(a.out, exist_ok=True)
    if a.motion:
        qa_ = json.load(open(a.motion, encoding='utf-8'))['clips']
        only = [s for s in a.only.split(',') if s]
        todo = []
        for clip, r in qa_.items():
            we = (r.get('motion') or {}).get('worst_elbow')
            if not we or (only and clip not in only):
                continue
            todo.append((a.spec, a.build, a.out, clip, int(we['frame']), we['side'], we['what'], a.half))
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max(1, min(a.jobs, len(todo)))) as ex:
            for line in ex.map(strip, todo):
                print(line, flush=True)
        sys.exit(0)
    only = [s for s in a.only.split(',') if s]
    todo = [(a.spec, a.build, a.out, a.shots) + p for p in POSES if not only or any(p[0].startswith(o) for o in only)]
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(min(a.jobs, len(todo))) as ex:
        for line in ex.map(one, todo):
            print(line, flush=True)

#!/usr/bin/env python3
"""Pictures of a factory angler body in the real game (a built Unity player), close up and from 3 m, at noon.

    python -I tools/angler_factory/game_shots.py --player DIR --models DIR --out DIR [--body anglerka] [--quality 4]

--player is a built game (FishingSim.exe beside FishingSim_Data): use a copy of your own, never a build another session
is running. Its StreamingAssets/Models/angler/<files from --models> are replaced (each file removed first, so a
hard-linked copy of a build never writes through to the original). Then the game runs its angler smoke
(FISHSIM_SMOKE_ONLY=angler): the player's body from 3.2 m at 0/45/90/180 deg (angler_around_*), then the angler by the
water held in the clips' poses (FISHSIM_NPC_LIVE) for the close-ups below; npc_NNN.png/.txt are renamed to the shot's name.
Run it through the heavy queue: the game takes the GPU.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

SHOTS = [
    # name, fields of the live file (clip, u or mark, yaw: 0 in front, 90 his right, 180 behind; dist and up in m; aim)
    ("head_front", dict(clip="hold_idle", u=0.5, mark="", aim="head", yaw=15, dist=0.75, up=0.0, fov=35)),
    ("head_side", dict(aim="head", yaw=80, dist=0.8, up=0.02, fov=35)),
    ("head_back", dict(aim="head", yaw=160, dist=0.85, up=0.05, fov=35)),
    ("hold_3m", dict(aim="body", yaw=30, dist=3.0, up=0.15, fov=42)),
    ("hold_3m_back", dict(aim="body", yaw=200, dist=3.0, up=0.15, fov=42)),
    ("cast_back_armpit", dict(clip="cast_overhead_p70", mark="back", aim="body", yaw=110, dist=1.4, up=0.2, fov=42)),
    ("cast_back_3m", dict(aim="body", yaw=60, dist=3.0, up=0.15, fov=42)),
    ("reel_close", dict(clip="reel_loop", mark="", u=0.25, aim="body", yaw=35, dist=1.3, up=0.1, fov=40)),
    ("fight_3m", dict(clip="fight_pump", mark="pump", aim="body", yaw=-40, dist=3.0, up=0.15, fov=42)),
]

# --set diag: the realism review (face, hands, cloth, tears at the joints, near and mid distance)
DIAG = [
    ("face_front", dict(clip="hold_idle", u=0.5, mark="", aim="head", yaw=12, dist=0.55, up=-0.02, fov=30)),
    ("face_34", dict(aim="head", yaw=45, dist=0.55, up=0.0, fov=30)),
    ("face_side", dict(aim="head", yaw=85, dist=0.6, up=0.02, fov=30)),
    ("hand_r", dict(aim="hand_r", yaw=70, dist=0.38, up=0.08, fov=35)),
    ("hand_r_top", dict(aim="hand_r", yaw=20, dist=0.4, up=0.25, fov=35)),
    ("chest", dict(aim="body", yaw=20, dist=1.0, up=0.3, fov=40)),
    ("hold_3m", dict(aim="body", yaw=30, dist=3.0, up=0.15, fov=42)),
    ("mid_7m", dict(aim="body", yaw=40, dist=7.0, up=0.3, fov=40)),
    ("back_3m", dict(aim="body", yaw=200, dist=3.0, up=0.15, fov=42)),
    ("hand_l_reel", dict(clip="reel_loop", mark="", u=0.25, aim="hand_l", yaw=-60, dist=0.38, up=0.1, fov=35)),
    ("reel_1m", dict(aim="body", yaw=35, dist=1.2, up=0.1, fov=40)),
    ("cast_back_armpit", dict(clip="cast_overhead_p70", mark="back", aim="body", yaw=110, dist=1.3, up=0.2, fov=42)),
    ("cast_front", dict(aim="body", yaw=-30, dist=1.6, up=0.2, fov=42)),
    ("fight_armpit", dict(clip="fight_pump", mark="pump", aim="body", yaw=90, dist=1.2, up=0.2, fov=42)),
    ("fight_3m", dict(aim="body", yaw=-40, dist=3.0, up=0.15, fov=42)),
]

# --set s0: the realism stages' before/after (needs a build whose NpcLive reads "hour", "weather" and "female"): the same
# shots at noon and in the golden hour under a clear sky, the man and the woman
# golden hour 17.2: the game's sun sets at 18:00 (18.6 is dusk, 9 deg under the horizon: the frames came out white)
_noon, _gold = dict(hour=12.0, weather="clear"), dict(hour=17.2, weather="clear")
S0 = []
for _who, _fem in (("man", False), ("woman", True)):
    for _when, _t in (("noon", _noon), ("gold", _gold)):
        S0 += [(f"{_who}_{_when}_face_front", dict(_t, female=_fem, clip="hold_idle", u=0.5, mark="", aim="head", yaw=12,
                                                    dist=0.55, up=-0.02, fov=30)),
               (f"{_who}_{_when}_face_34", dict(aim="head", yaw=45, dist=0.55, up=0.0, fov=30)),
               (f"{_who}_{_when}_hand_r", dict(aim="hand_r", yaw=70, dist=0.38, up=0.08, fov=35)),
               (f"{_who}_{_when}_hand_r_top", dict(aim="hand_r", yaw=20, dist=0.4, up=0.25, fov=35)),
               (f"{_who}_{_when}_chest", dict(aim="body", yaw=20, dist=1.0, up=0.3, fov=40)),
               (f"{_who}_{_when}_hold_3m", dict(aim="body", yaw=30, dist=3.0, up=0.15, fov=42))]

# --set face: the face stage's before/after: noon close-ups (face, eye, ear in the light, hands) and two evening shots
# in the golden hour (17.2 h)
FACE = []
for _who, _fem in (("man", False), ("woman", True)):
    FACE += [(f"{_who}_noon_face_front", dict(_noon, female=_fem, clip="hold_idle", u=0.5, mark="", aim="head", yaw=12,
                                                dist=0.55, up=-0.02, fov=30)),
             (f"{_who}_noon_face_34", dict(aim="head", yaw=45, dist=0.55, up=0.0, fov=30)),
             (f"{_who}_noon_eye", dict(aim="head", yaw=20, dist=0.36, up=-0.02, fov=22)),   # the head's aim point is ~2 cm over the eyes
             (f"{_who}_noon_ear", dict(aim="head", yaw=95, dist=0.45, up=0.0, fov=28)),
             (f"{_who}_noon_hand_r", dict(aim="hand_r", yaw=70, dist=0.38, up=0.08, fov=35)),
             (f"{_who}_gold_face_34", dict(_gold, aim="head", yaw=45, dist=0.55, up=0.0, fov=30)),
             (f"{_who}_gold_hand_r", dict(aim="hand_r", yaw=70, dist=0.38, up=0.08, fov=35))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--player", required=True)
    ap.add_argument("--models", default="", help="folder with the body files to put in (angler_v03.glb/.json, ...); empty: the build's own")
    ap.add_argument("--set", default="", help="diag: the realism review shots; s0: the realism stages' before/after (noon and golden hour, man and woman)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--body", default="", help="anglerka: the female body for every factory angler")
    ap.add_argument("--quality", default="4")
    ap.add_argument("--timeout", type=float, default=1500)
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    dst = os.path.join(a.player, "FishingSim_Data", "StreamingAssets", "Models", "angler")
    shots = {"diag": DIAG, "s0": S0, "face": FACE}.get(a.set, SHOTS)
    for f in (sorted(os.listdir(a.models)) if a.models else []):
        if f.endswith((".glb", ".json")):
            target = os.path.join(dst, f)
            if os.path.exists(target):
                os.remove(target)
            shutil.copyfile(os.path.join(a.models, f), target)
            print("put", f)
    live = os.path.join(out, "npc.json")
    if os.path.exists(live):
        os.remove(live)
    env = dict(os.environ, FISHSIM_SMOKE="1", FISHSIM_SMOKE_ONLY="angler", FISHSIM_NO_SAVE="1", FISHSIM_SMOKE_DIR=out,
               FISHSIM_SMOKE_QUALITY=a.quality, FISHSIM_SMOKE_VIEW="2", FISHSIM_SMOKE_LOAD_S="900", FISHSIM_NPC_LIVE=live)
    if a.body:
        env["FISHSIM_ANGLER_BODY"] = a.body
    log = os.path.join(out, "player.log")
    game = subprocess.Popen([os.path.join(a.player, "FishingSim.exe"), "-screen-width", "1920", "-screen-height", "1080",
                             "-screen-fullscreen", "0", "-logFile", log], env=env)
    start = time.time()

    def logged(text):
        try:
            return text in open(log, encoding="utf-8", errors="replace").read()
        except OSError:
            return False

    try:
        while not logged("SMOKE angler live npc: watching"):
            if game.poll() is not None or time.time() - start > a.timeout:
                raise SystemExit(f"the game ended or timed out before the live review (see {log})")
            time.sleep(2)
        print("live review started after", int(time.time() - start), "s")
        for k, (name, fields) in enumerate(shots):
            pic = os.path.join(out, f"npc_{k:03d}.png")
            with open(live, "w", encoding="utf-8") as f:
                json.dump(fields, f)
            t0 = time.time()
            while not os.path.exists(pic):
                if game.poll() is not None or time.time() - t0 > 120:
                    raise SystemExit(f"no picture for {name} (see {log})")
                time.sleep(0.5)
            time.sleep(1.0)
            for ext in (".png", ".txt"):
                src = os.path.join(out, f"npc_{k:03d}{ext}")
                if os.path.exists(src):
                    os.replace(src, os.path.join(out, f"{k:02d}_{name}{ext}"))
            print("shot", name)
            time.sleep(1.2)   # the file's time stamp must change for the next shot
        with open(live, "w", encoding="utf-8") as f:
            json.dump({"quit": True}, f)
        try:
            game.wait(timeout=120)
        except subprocess.TimeoutExpired:
            game.kill()
    finally:
        if game.poll() is None:
            game.kill()
    print("done in", int(time.time() - start), "s:", out)


if __name__ == "__main__":
    main()

"""Mereholm Marketing Video Factory.

    python -I tools/marketing/factory.py <command> [options]

Commands (each also in Unity: Tools > Marketing > Video Factory):
    campaign        manifest, timelines, storyboards, camera paths, captions, descriptions, calendar (all text)
    storyboards     storyboards (with frames from the raw takes once recorded)
    camera-paths    planned camera moves per take, and the recorded paths (SVG) once recorded
    timelines       the event schedule of every video and the director's shot lists
    build           builds the recording player (Unity batch, through the PC's heavy-job queue)
    record          records takes on the built game  (--video A01 | --all | --pilots, --shots ID,ID)
    captions        caption/overlay files (.ass for the render, .srt for the platforms)
    voiceover       narration scripts; --tts sapi also speaks them with Windows' own voice (offline, free)
    render          edits the final 30 s videos with FFmpeg (--video / --all / --pilots, --master for 2160x3840)
    qa              checks the finals and the takes, writes QAReports (--video / --all / --pilots)
    package         the social media package (videos, thumbnails, texts, captions, calendar)
    all             campaign, record, captions, voiceover, render, qa, package (--pilots: the three pilot videos)

Only the standard library; pictures and sound go through FFmpeg (FISHSIM_FFMPEG or X:/Gra/tools/ffmpeg/bin).
Nothing is published or uploaded anywhere: the package is a folder for a person to post by hand.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import campaign as C  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CAMPAIGN_NAME = os.environ.get("MEREHOLM_CAMPAIGN", "Campaign_01")
OUT = ROOT / "Marketing" / CAMPAIGN_NAME
FOLDERS = ["RawFootage", "Storyboards", "CameraPaths", "Timelines", "FinalVideos", "Thumbnails", "Captions",
           "Voiceovers", "SocialDescriptions", "QAReports", "PublishingCalendar", "SocialMediaPackage"]
W, H, FPS = 1080, 1920, 60
OVERLAP = 0.6                       # each take is recorded this much longer than its segment (room for transitions)
GAME_EXE = Path(os.environ.get("MEREHOLM_GAME_EXE", ROOT / "build" / "marketing" / "Windows" / "FishingSim.exe"))
HEAVY = Path(os.environ.get("MEREHOLM_HEAVY_QUEUE", "X:/Gra/heavy-queue/run.sh"))
FONT = os.environ.get("MEREHOLM_FONT", "Bahnschrift")
FONT_DIR = os.environ.get("MEREHOLM_FONT_DIR", "C:/Windows/Fonts")
LOUDNESS = -14.0                    # LUFS, the short-video platforms' normalisation target
# safe area for 9:16 on TikTok / Reels / Shorts: their UI covers the top ~210 px, the bottom ~400 px and the right ~150 px
SAFE = {"top": 230, "bottom": 1500, "left": 80, "right": 920}


def log(*a):
    print(*a, flush=True)


def ffmpeg_path(tool="ffmpeg") -> str | None:
    env = os.environ.get("FISHSIM_FFMPEG")
    cands = []
    if env:
        p = Path(env)
        cands.append(p if tool == "ffmpeg" else p.with_name(tool + p.suffix))
    cands += [Path("X:/Gra/tools/ffmpeg/bin") / f"{tool}.exe"]
    for c in cands:
        if c.exists():
            return str(c)
    return shutil.which(tool)


def need_ffmpeg(tool="ffmpeg") -> str:
    p = ffmpeg_path(tool)
    if not p:
        sys.exit(f"ERROR: {tool} not found (set FISHSIM_FFMPEG to ffmpeg.exe, or unpack it to X:/Gra/tools/ffmpeg/bin)")
    return p


def videos(args) -> list[dict]:
    if getattr(args, "video", None):
        wanted = [v.strip() for v in args.video.split(",")]
        out = [v for v in C.CAMPAIGN if v["id"] in wanted]
        missing = set(wanted) - {v["id"] for v in out}
        if missing:
            sys.exit(f"ERROR: unknown video(s) {', '.join(sorted(missing))}")
        return out
    if getattr(args, "pilots", False):
        return [v for v in C.CAMPAIGN if v["pilot"]]
    return list(C.CAMPAIGN)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48]


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, data):
    write(path, json.dumps(data, indent=2, ensure_ascii=False))


# ===================================================================== the timeline of a video

def takes_of(v: dict) -> list[dict]:
    """The takes a video needs, with ids: <video>_<segment>[a|b]; each recorded OVERLAP longer than its segment."""
    out = []
    for i, s in enumerate(v["segments"]):
        pairs = []
        if s["shot"]:
            pairs.append(("", s["shot"]))
        if s["compare"]:
            pairs += [("a", s["compare"][0]), ("b", s["compare"][1])]
        for suffix, shot in pairs:
            t = dict(shot)
            t["id"] = f"{v['id']}_{i + 1:02d}{suffix}"
            t["seconds"] = round(s["dur"] + OVERLAP, 3)
            out.append(t)
    return out


def timeline(v: dict) -> dict:
    """The event schedule: when each segment, transition, caption, overlay and sound plays (seconds of the final)."""
    t = 0.0
    segs = []
    style = C.STYLE[v["series"]]
    for i, s in enumerate(v["segments"]):
        trans = s["trans"] or style["transitions"][i % len(style["transitions"])]
        if i == len(v["segments"]) - 1:
            trans_out = None
        else:
            nxt = v["segments"][i + 1]
            trans_out = nxt["trans"] or style["transitions"][(i + 1) % len(style["transitions"])]
        src = "take" if s["shot"] else "compare" if s["compare"] else "still"
        kind = (s["shot"] or (s["compare"][0] if s["compare"] else {})).get("kind", "") if src != "still" else "devlog"
        segs.append({
            "index": i + 1, "start": round(t, 3), "end": round(t + s["dur"], 3), "role": s["role"], "source": src,
            "take": f"{v['id']}_{i + 1:02d}" if src != "still" else None, "still": s["still"], "kind": kind,
            "caption": s["text"], "transition_out": trans_out, "data": s["data"], "labels": s["labels"],
            "shot": s["shot"] or (s["compare"][1] if s["compare"] else None),
        })
        t += s["dur"]
    events = [
        {"t": 0.0, "event": "hook", "text": v["hook"]},
        {"t": 2.0, "event": "topic"},
        {"t": 8.0, "event": "demonstration"},
        {"t": 22.0, "event": "best moment"},
        {"t": 27.0, "event": "call to action", "text": v["cta"]},
        {"t": 30.0, "event": "end"},
    ]
    return {"id": v["id"], "title": v["title"], "duration": round(t, 3), "fps": FPS, "size": [W, H],
            "segments": segs, "events": events, "cta": v["cta"], "thumbnail_at": v["thumb"]}


def honesty(seg: dict) -> str:
    """The small label on screen: where the picture comes from."""
    if seg["source"] == "still":
        return "DEV SCREENSHOT"
    shot = seg["shot"] or {}
    if shot.get("type") == "timelapse":
        return "IN-GAME · TIMELAPSE"
    if shot.get("slowmo", 1) > 1:
        return "IN-GAME · SLOW MOTION"
    if shot.get("type") == "first_person":
        return "IN-GAME · GAMEPLAY"
    if shot.get("action", "none") != "none":
        return "IN-GAME · GAMEPLAY · FREE CAMERA"
    return "IN-GAME · CINEMATIC CAMERA"


def shot_list(v: dict, takes: list[dict], width=W, height=H) -> dict:
    """The director's MarketingShotList for a video (takes ordered by map: fewer map loads)."""
    order = C.LOCATIONS
    ordered = sorted(takes, key=lambda t: (order.index(t["map"]) if t["map"] in order else 99, t["id"]))
    ff = ffmpeg_path() or ""
    return {"video": v["id"], "output": str(OUT / "RawFootage" / v["id"]), "width": width, "height": height,
            "fps": FPS, "quality": 5, "view": 2, "ffmpeg": ff, "jpegQuality": 96,
            "shots": [{k: t[k] for k in list(C.SHOT_DEFAULTS) + ["id"]} for t in ordered]}


# ===================================================================== campaign (text)

def cmd_campaign(args):
    C.validate()
    for f in FOLDERS:
        (OUT / f).mkdir(parents=True, exist_ok=True)
    manifest = {
        "campaign": CAMPAIGN_NAME, "game": f"{C.GAME}: {C.SUBTITLE}", "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "format": {"width": W, "height": H, "fps": FPS, "duration": 30, "video": "H.264 High, yuv420p", "audio": "AAC 48 kHz stereo",
                   "loudness_lufs": LOUDNESS, "optional_master": "2160x3840"},
        "structure": {"hook": "0-2 s", "topic": "2-8 s", "demonstration": "8-22 s", "best_moment": "22-27 s", "cta": "27-30 s"},
        "rules": ["Footage is recorded from the game (Unity HDRP) by an automated director; no pre-rendered or fake gameplay.",
                  "Cinematic cameras, slow motion, timelapses and development screenshots are labelled on screen.",
                  "Fish hooked by the recording script and disabled line breaks are disclosed in the descriptions.",
                  "No Steam wishlist call to action until a Steam page exists. Nothing is published without the owner's approval.",
                  "No music without commercial rights: the videos use the game's own sound."],
        "series": C.SERIES,
        "videos": [],
    }
    for v in C.CAMPAIGN:
        tl = timeline(v)
        takes = takes_of(v)
        manifest["videos"].append({
            "id": v["id"], "series": v["series"], "series_name": C.SERIES[v["series"]], "title": v["title"], "hook": v["hook"],
            "cta": v["cta"], "pilot": v["pilot"], "takes": [t["id"] for t in takes],
            "maps": sorted({t["map"] for t in takes}), "footage_source": footage_source(v),
            "substitution_note": v["note"], "final": f"FinalVideos/{v['id']}_{slug(v['title'])}.mp4",
            "thumbnail": f"Thumbnails/{v['id']}.jpg", "captions": f"Captions/{v['id']}.srt",
            "description": f"SocialDescriptions/{v['id']}.md", "hashtags": v["tags"], "status": "planned",
        })
        write_json(OUT / "Timelines" / f"{v['id']}.json", tl)
        write_json(OUT / "Timelines" / f"{v['id']}_shots.json", shot_list(v, takes))
        write_storyboard(v, tl)
        write_camera_plan(v, takes)
        write_captions(v, tl)
        write_description(v)
    write_json(OUT / "campaign_manifest.json", manifest)
    write_calendar()
    write(OUT / "README.md", readme())
    write(OUT / ".gitignore", "RawFootage/\nFinalVideos/*.mp4\nSocialMediaPackage/\nQAReports/*.jpg\nStoryboards/*/\nThumbnails/*.jpg\nVoiceovers/*.wav\n")
    log(f"campaign: {len(C.CAMPAIGN)} videos written to {OUT}")


def footage_source(v: dict) -> str:
    parts = set()
    for s in v["segments"]:
        if s["still"]:
            parts.add("development screenshots from docs/GraphicsOverhaul/img")
        for shot in ([s["shot"]] if s["shot"] else []) + (list(s["compare"]) if s["compare"] else []):
            parts.add("in-game recording (gameplay systems driven by the director)" if shot["kind"] == "gameplay" or shot["action"] != "none"
                      else "in-game recording (cinematic free camera)")
            if shot["action"] in ("fight", "land"):
                parts.add("fish hooked by the recording script; the fight is the game's model; line breaks disabled while filming")
    return "; ".join(sorted(parts))


def write_storyboard(v: dict, tl: dict):
    rows = []
    for seg in tl["segments"]:
        shot = seg["shot"] or {}
        if seg["source"] == "still":
            what = f"still `{seg['still']}` (slow push-in over a blurred copy)"
        else:
            what = (f"{shot.get('type')} · {shot.get('subject')} · action {shot.get('action')} · "
                    f"{C.LOCATION_NAMES.get(shot.get('map'), shot.get('map'))} {shot.get('hour'):.2f} h {shot.get('weather')}"
                    + (f" · slow ×{shot['slowmo']}" if shot.get("slowmo", 1) > 1 else "")
                    + (f" · timelapse {shot['timelapse']} h/s" if shot.get("timelapse") else "")
                    + (f" · compare {seg['labels'][0]} | {seg['labels'][1]}" if seg["source"] == "compare" else ""))
        frame = OUT / "Storyboards" / v["id"] / f"{seg['index']:02d}.jpg"
        pic = f"![]({v['id']}/{seg['index']:02d}.jpg)" if frame.exists() else "(frame after recording)"
        rows.append(f"| {seg['start']:.1f}-{seg['end']:.1f} s | {seg['role']} | {what} | {seg['caption'] or '—'} | "
                    f"{honesty(seg)} | {seg['transition_out'] or 'end'} | {pic} |")
    text = f"""# {v['id']} — {v['title']}

Series {v['series']}: {C.SERIES[v['series']]}{'  ·  **pilot**' if v['pilot'] else ''}

- Hook (0-2 s): {v['hook']}
- CTA (27-30 s): {v['cta']}
- Thumbnail frame: {v['thumb']:.1f} s
- Footage: {footage_source(v)}
{('- Substitution: ' + v['note']) if v['note'] else ''}

| Time | Part | Shot | Caption | On-screen label | Transition out | Frame |
|---|---|---|---|---|---|---|
""" + "\n".join(rows) + "\n"
    write(OUT / "Storyboards" / f"{v['id']}.md", text)


def write_camera_plan(v: dict, takes: list[dict]):
    lines = [f"# {v['id']} camera paths", "",
             "Planned moves (the director computes each frame live round the moving subject, smoothed by critically damped "
             "springs, pulled out of the ground, the pier and colliders; yaw 0 = from the angler's side looking out).", ""]
    for t in takes:
        move = []
        if t["yaw"] != t["yawEnd"]:
            move.append(f"yaw {t['yaw']:.0f}→{t['yawEnd']:.0f}°")
        if t["distanceEnd"] > 0 and t["distanceEnd"] != t["distance"]:
            move.append(f"distance {t['distance']}→{t['distanceEnd']} m")
        if t["heightEnd"] != t["height"]:
            move.append(f"height {t['height']}→{t['heightEnd']} m")
        if t["fovEnd"] > 0:
            move.append(f"fov {t['fov']}→{t['fovEnd']}°")
        lines.append(f"- **{t['id']}** {t['type']} on {t['subject']} ({t['seconds']} s, fov {t['fov']}°, "
                     f"{'DOF f/' + str(t['aperture']) if t['dof'] else 'no DOF'}): {', '.join(move) or 'locked off / follows the subject'}")
        csv_path = OUT / "RawFootage" / v["id"] / t["id"] / "camera.csv"
        if csv_path.exists():
            svg = OUT / "CameraPaths" / f"{t['id']}.svg"
            write(svg, path_svg(read_csv(csv_path), t["id"]))
            lines.append(f"  - recorded path: [{svg.name}]({svg.name})")
    write(OUT / "CameraPaths" / f"{v['id']}.md", "\n".join(lines) + "\n")


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k, val in r.items():
            try:
                r[k] = float(val)
            except (TypeError, ValueError):
                pass
    return rows


def path_svg(rows: list[dict], title: str) -> str:
    """Top view of the camera's path (x, z) and its height over time."""
    if not rows:
        return "<svg xmlns='http://www.w3.org/2000/svg'/>"
    xs, zs, ys = [r["x"] for r in rows], [r["z"] for r in rows], [r["y"] for r in rows]
    span = max(max(xs) - min(xs), max(zs) - min(zs), 0.05)
    def px(x, z):
        return 20 + (x - min(xs)) / span * 360, 20 + (z - min(zs)) / span * 360
    pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in (px(x, z) for x, z in zip(xs, zs)))
    ymin, ymax = min(ys), max(max(ys), min(ys) + 0.05)
    hpts = " ".join(f"{420 + i / max(1, len(ys) - 1) * 360:.1f},{380 - (y - ymin) / (ymax - ymin) * 360:.1f}" for i, y in enumerate(ys))
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='800' height='420' font-family='sans-serif' font-size='12'>"
            f"<rect width='800' height='420' fill='#111'/><text x='20' y='14' fill='#ccc'>{title}: top view ({span:.2f} m)</text>"
            f"<polyline points='{pts}' fill='none' stroke='#f0b840' stroke-width='2'/>"
            f"<text x='420' y='14' fill='#ccc'>height {ymin:.2f}..{ymax:.2f} m over the take</text>"
            f"<polyline points='{hpts}' fill='none' stroke='#70c0e8' stroke-width='2'/></svg>")


# ===================================================================== captions and overlays

def ass_time(t: float) -> str:
    t = max(0.0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def wrap(text: str, width: int) -> str:
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        if len(cur) + len(w_) + 1 > width and cur:
            lines.append(cur)
            cur = w_
        else:
            cur = (cur + " " + w_).strip()
    if cur:
        lines.append(cur)
    return "\n".join(lines)


def data_values(v: dict, seg: dict) -> list[tuple[float, str]]:
    """Live numbers from the take's camera log (tension kg / spool %), every 0.2 s of the segment."""
    if not seg["data"] or not seg["take"]:
        return []
    path = OUT / "RawFootage" / v["id"] / seg["take"] / "camera.csv"
    if not path.exists():
        return []
    rows = read_csv(path)
    out = []
    t = 0.0
    while t < seg["end"] - seg["start"] - 0.05:
        r = rows[min(len(rows) - 1, int(t * FPS))]
        if seg["data"] == "tension":
            if str(r.get("state")) == "Fight":
                out.append((t, f"LINE TENSION {r['tension']:.1f} kg   LINE OUT {r['line_out']:.0f} m"))
        elif seg["data"] == "spool":
            out.append((t, f"SPOOL {max(0.0, min(1.0, r['spool'])) * 100:.0f} %   LINE OUT {r['line_out']:.0f} m"))
        t += 0.2
    return out


def write_captions(v: dict, tl: dict):
    """The .ass file the render burns in (captions, hook, logo, honesty labels, live data, CTA) and an .srt."""
    accent = C.STYLE[v["series"]]["accent"]
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{FONT},66,&H00FFFFFF,&H00FFFFFF,&H00101010,&H96000000,1,0,0,0,100,100,0,0,1,5,3,2,{SAFE['left'] + 20},{W - SAFE['right'] + 20},{H - SAFE['bottom'] + 40},1
Style: Hook,{FONT},88,&H00FFFFFF,&H00FFFFFF,&H00101010,&H96000000,1,0,0,0,100,100,0,0,1,6,4,8,{SAFE['left'] + 10},{W - SAFE['right'] + 10},560,1
Style: Logo,{FONT},44,&H30FFFFFF,&H00FFFFFF,&H60101010,&H00000000,1,0,0,0,100,100,6,0,1,2,0,8,0,0,{SAFE['top'] + 20},1
Style: Tag,{FONT},28,&H40FFFFFF,&H00FFFFFF,&H70101010,&H00000000,0,0,0,0,100,100,3,0,1,2,0,8,0,0,{SAFE['top'] + 74},1
Style: Data,{FONT},40,{accent},&H00FFFFFF,&H00101010,&H80000000,1,0,0,0,100,100,1,0,3,10,0,8,0,0,{SAFE['top'] + 130},1
Style: Label,{FONT},42,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,1,0,0,0,100,100,2,0,1,4,2,7,0,0,0,1
Style: CTA,{FONT},84,&H00FFFFFF,&H00FFFFFF,{accent},&H96000000,1,0,0,0,100,100,0,0,1,6,4,5,{SAFE['left'] + 10},{W - SAFE['right'] + 10},0,1
Style: CTASub,{FONT},46,&H20FFFFFF,&H00FFFFFF,&H00101010,&H96000000,1,0,0,0,100,100,4,0,1,3,2,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    srt = []
    n = 0
    end = tl["duration"]
    # logo all along (but under the CTA), honesty label per segment
    ev.append(f"Dialogue: 1,{ass_time(0)},{ass_time(27.0)},Logo,,0,0,0,,{{\\fad(300,300)}}{C.GAME.upper()}")
    for seg in tl["segments"]:
        s0, s1 = seg["start"], min(seg["end"], 27.0)
        if s1 > s0:
            ev.append(f"Dialogue: 1,{ass_time(s0)},{ass_time(s1)},Tag,,0,0,0,,{{\\fad(150,150)}}{honesty(seg)}")
    # the hook: large, upper third, pops in
    ev.append(f"Dialogue: 3,{ass_time(0.05)},{ass_time(2.0)},Hook,,0,0,0,,"
              f"{{\\fad(80,180)\\fscx86\\fscy86\\t(0,180,\\fscx100\\fscy100)\\3c{accent}}}{esc(wrap(v['hook'], 20))}")
    n += 1
    srt.append(f"{n}\n{srt_time(0.05)} --> {srt_time(2.0)}\n{v['hook']}\n")
    for seg in tl["segments"]:
        if seg["caption"] and seg["role"] != "hook":
            s0, s1 = seg["start"] + 0.15, min(seg["end"], 27.0) - 0.1
            if s1 > s0:
                ev.append(f"Dialogue: 2,{ass_time(s0)},{ass_time(s1)},Caption,,0,0,0,,"
                          f"{{\\fad(140,140)\\fscx94\\fscy94\\t(0,160,\\fscx100\\fscy100)}}{esc(wrap(seg['caption'], 26))}")
                n += 1
                srt.append(f"{n}\n{srt_time(s0)} --> {srt_time(s1)}\n{seg['caption']}\n")
        elif seg["caption"] and seg["role"] == "hook" and seg["caption"] != v["hook"]:
            pass
        if seg["labels"]:
            a, b = seg["labels"]
            ev.append(f"Dialogue: 2,{ass_time(seg['start'])},{ass_time(min(seg['end'], 27.0))},Label,,0,0,0,,{{\\an7\\pos({SAFE['left']},{SAFE['top'] + 200})}}{a}")
            ev.append(f"Dialogue: 2,{ass_time(seg['start'])},{ass_time(min(seg['end'], 27.0))},Label,,0,0,0,,{{\\an9\\pos({SAFE['right']},{SAFE['top'] + 200})}}{b}")
        vals = data_values(v, seg)
        for i, (t, text) in enumerate(vals):
            t0 = seg["start"] + t
            t1 = seg["start"] + (vals[i + 1][0] if i + 1 < len(vals) else seg["end"] - seg["start"])
            t1 = min(t1, 27.0)
            if t1 > t0:
                ev.append(f"Dialogue: 2,{ass_time(t0)},{ass_time(t1)},Data,,0,0,0,,{text}")
    # the CTA: punch in, hold, the game's name under it
    ev.append(f"Dialogue: 4,{ass_time(27.0)},{ass_time(end)},CTA,,0,0,0,,"
              f"{{\\an5\\pos({(SAFE['left'] + SAFE['right']) // 2},{H // 2 - 80})\\fad(150,0)\\fscx70\\fscy70\\t(0,220,\\fscx108\\fscy108)\\t(220,420,\\fscx100\\fscy100)}}{esc(wrap(v['cta'], 18))}")
    ev.append(f"Dialogue: 4,{ass_time(27.25)},{ass_time(end)},CTASub,,0,0,0,,"
              f"{{\\an5\\pos({(SAFE['left'] + SAFE['right']) // 2},{H // 2 + 110})\\fad(250,0)}}{C.GAME}: {C.SUBTITLE}")
    n += 1
    srt.append(f"{n}\n{srt_time(27.0)} --> {srt_time(end)}\n{v['cta']}\n{C.GAME}: {C.SUBTITLE}\n")
    write(OUT / "Captions" / f"{v['id']}.ass", head + "\n".join(ev) + "\n")
    write(OUT / "Captions" / f"{v['id']}.srt", "\n".join(srt))


def write_description(v: dict):
    tags = " ".join(v["tags"])
    text = f"""# {v['id']} — {v['title']}

## EN
**{v['title']}**

{v['hook']}

{v['desc_en']}

{v['cta']}

{tags}

## PL
**{v['title']}**

{v['desc_pl']}

{ {'Follow the development': 'Obserwuj rozwój gry', 'Would you play this?': 'Zagrałbyś w to?', 'What should I add next?': 'Co mam dodać w następnej kolejności?', 'Real life or video game?': 'Prawdziwe życie czy gra?'}[v['cta']] }

{tags}

## Footage
{footage_source(v)}
{('Substitution: ' + v['note']) if v['note'] else ''}

## Platform notes
- TikTok / Instagram Reels / YouTube Shorts: 1080×1920, 30 s, 60 fps, H.264 + AAC, captions burnt in (safe area kept); SRT in Captions/.
- Cover: Thumbnails/{v['id']}.jpg.
- Do not add "Wishlist on Steam" until the Steam page exists.
"""
    write(OUT / "SocialDescriptions" / f"{v['id']}.md", text)


def write_calendar():
    """30 days, one video a day: the pilots first, then the series interleaved; drafts until the owner approves."""
    start = dt.date.today() + dt.timedelta(days=1)
    pilots = [v for v in C.CAMPAIGN if v["pilot"]]
    rest = [v for v in C.CAMPAIGN if not v["pilot"]]
    by_series = {s: [v for v in rest if v["series"] == s] for s in C.SERIES}
    order = list(pilots)
    while any(by_series.values()):
        for s in C.SERIES:
            if by_series[s]:
                order.append(by_series[s].pop(0))
    slots = ["18:00", "19:30", "12:30"]
    rows = [["date", "weekday", "time", "video", "series", "title", "platforms", "cta", "file", "status"]]
    for i, v in enumerate(order[:30]):
        d = start + dt.timedelta(days=i)
        rows.append([d.isoformat(), d.strftime("%a"), slots[i % len(slots)] if d.weekday() < 5 else "11:00", v["id"],
                     C.SERIES[v["series"]], v["title"], "TikTok; Instagram Reels; YouTube Shorts", v["cta"],
                     f"FinalVideos/{v['id']}_{slug(v['title'])}.mp4", "draft - needs owner approval"])
    path = OUT / "PublishingCalendar" / "calendar_30_days.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


def readme() -> str:
    return f"""# {C.GAME}: {C.SUBTITLE} — {CAMPAIGN_NAME}

Generated by `python -I tools/marketing/factory.py` (Unity: Tools > Marketing > Video Factory).
Rebuild after a game update: `factory.py build`, then `factory.py all` (or `--pilots`).

| Folder | What |
|---|---|
| RawFootage/<video>/<take>/ | the game's recordings: video.mp4 (or frames/), audio.wav, camera.csv (per-frame camera, clearance, focus, game state), take.json |
| Storyboards/ | per video: timeline table, on-screen labels, frames from the takes |
| CameraPaths/ | planned moves and the recorded paths (SVG) |
| Timelines/ | the event schedule (<id>.json) and the director's shot lists (<id>_shots.json) |
| Captions/ | <id>.ass (burnt in: captions, hook, logo, labels, live data, CTA) and <id>.srt |
| Voiceovers/ | narration scripts (and optional local TTS WAVs) |
| FinalVideos/ | the 30 s 1080x1920 60 fps H.264/AAC videos |
| Thumbnails/ | covers |
| SocialDescriptions/ | EN + PL texts, hashtags, footage notes |
| QAReports/ | checks per video (specs, black/frozen frames, loudness, exposure, camera smoothness and clearance, safe area) |
| PublishingCalendar/ | 30-day schedule (drafts: nothing is published automatically) |
| SocialMediaPackage/ | everything to post, per video |

Heavy outputs (footage, videos, pictures) are not committed (see .gitignore here).
"""


# ===================================================================== build and record (through the heavy-job queue)

def heavy(label: str, argv: list[str], env: dict | None = None) -> int:
    full = dict(os.environ)
    if env:
        full.update(env)
    if HEAVY.exists():
        bash = shutil.which("bash") or "C:/Program Files/Git/bin/bash.exe"
        cmd = [bash, str(HEAVY).replace("\\", "/"), f"marketing-factory: {label}"] + argv
    else:
        cmd = argv
    log("RUN", " ".join(f'"{a}"' if " " in a else a for a in cmd))
    return subprocess.call(cmd, env=full)


def cmd_build(args):
    unity = os.environ.get("UNITY_EXE", "C:/Program Files/Unity/Hub/Editor/6000.6.4f1/Editor/Unity.exe")
    GAME_EXE.parent.mkdir(parents=True, exist_ok=True)
    rc = heavy("Unity build (recording player)", [unity, "-batchmode", "-quit", "-projectPath", str(ROOT / "unity"),
               "-executeMethod", "FishingSim.EditorTools.BuildGame.Build", "-buildTarget", "StandaloneWindows64",
               "-customBuildPath", str(GAME_EXE), "-logFile", str(GAME_EXE.parent.parent / "unity.log")])
    if rc != 0 or not GAME_EXE.exists():
        sys.exit(f"ERROR: build failed (rc {rc}); see {GAME_EXE.parent.parent / 'unity.log'}")
    log("build OK:", GAME_EXE)


def take_ok(d: Path) -> bool:
    """A take counts as recorded only when the game reported no error and wrote real footage."""
    meta = d / "take.json"
    if not meta.exists():
        return False
    try:
        m = json.loads(meta.read_text(encoding="utf-8"))
    except ValueError:
        return False
    video = d / m.get("video", "video.mp4")
    return not m.get("error") and ((video.exists() and video.stat().st_size > 100_000) or (d / "frames").is_dir())


def cmd_record(args):
    if not GAME_EXE.exists():
        sys.exit(f"ERROR: no recording player at {GAME_EXE} (run: factory.py build)")
    size = (2160, 3840) if args.master else (W, H)
    failed = []
    for v in videos(args):
        takes = takes_of(v)
        if args.shots:
            keep = set(args.shots.split(","))
            takes = [t for t in takes if t["id"] in keep]
        elif not args.force:
            takes = [t for t in takes if not take_ok(OUT / "RawFootage" / v["id"] / t["id"])]
        if not takes:
            log(f"record {v['id']}: all takes present (--force to redo)")
            continue
        sl = shot_list(v, takes, *size)
        path = OUT / "Timelines" / f"{v['id']}_record.json"
        write_json(path, sl)
        first = C.LOCATIONS.index(sl["shots"][0]["map"])
        logfile = OUT / "RawFootage" / v["id"] / "player.log"
        logfile.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        rc = heavy(f"record {v['id']} ({len(takes)} takes)",
                   [str(GAME_EXE), "-screen-fullscreen", "0", "-screen-width", "960", "-screen-height", "540", "-logFile", str(logfile)],
                   env={"FISHSIM_MARKETING": str(path), "FISHSIM_NO_SAVE": "1", "FISHSIM_SMOKE_LOCATION": str(first)})
        text = logfile.read_text(encoding="utf-8", errors="replace") if logfile.exists() else ""
        ok = f"MARKETING OK {v['id']}" in text
        for line in text.splitlines():
            if "MARKETING" in line:
                log("  " + line.strip())
        log(f"record {v['id']}: {'OK' if ok else 'FAILED'} (rc {rc}, {time.time() - t0:.0f} s)")
        if not ok:
            failed.append(v["id"])
    if failed:
        sys.exit(f"ERROR: recording failed for {', '.join(failed)}")


# ===================================================================== voiceover

def cmd_voiceover(args):
    for v in videos(args):
        tl = timeline(v)
        lines = v["vo"] or [v["hook"]] + [s["caption"] for s in tl["segments"] if s["caption"] and s["role"] not in ("hook", "cta")] + [v["cta"]]
        script = OUT / "Voiceovers" / f"{v['id']}_script.txt"
        write(script, "\n".join(lines) + "\n")
        if args.tts == "sapi":
            wav = OUT / "Voiceovers" / f"{v['id']}.wav"
            ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                  f"$s.Rate = 1; $s.SetOutputToWaveFile('{wav}'); $s.Speak([IO.File]::ReadAllText('{script}')); $s.Dispose()")
            subprocess.call(["powershell", "-NoProfile", "-Command", ps])
            log(f"voiceover {v['id']}: {wav.name} (Windows SAPI, local)")
        else:
            log(f"voiceover {v['id']}: script only (videos use the game's sound; --tts sapi for a local narration)")


# ===================================================================== render

def take_input(v: dict, take_id: str) -> tuple[list[str], Path | None]:
    d = OUT / "RawFootage" / v["id"] / take_id
    if (d / "video.mp4").exists():
        return ["-i", str(d / "video.mp4")], (d / "audio.wav" if (d / "audio.wav").exists() else None)
    if (d / "frames").exists():
        return ["-framerate", str(FPS), "-i", str(d / "frames" / "%06d.jpg")], (d / "audio.wav" if (d / "audio.wav").exists() else None)
    raise FileNotFoundError(f"missing take {take_id} (run: factory.py record --video {v['id']})")


def xfade_name(t: str) -> tuple[str, float]:
    if t == "cut":
        return "fade", 2.0 / FPS
    if t == "zoomin":
        return "zoomin", 0.35
    return t, 0.4


def cmd_render(args):
    ff = need_ffmpeg()
    for v in videos(args):
        render_video(ff, v, master=args.master)


def render_video(ff: str, v: dict, master=False):
    tl = timeline(v)
    write_captions(v, tl)  # the live data comes from the takes' logs
    inputs: list[str] = []
    fc: list[str] = []
    audio_parts: list[tuple[int, float, float]] = []   # (input index, start in final, length)
    n_in = 0
    segs = tl["segments"]
    trans = [xfade_name(s["transition_out"]) if s["transition_out"] else ("fade", 0.0) for s in segs]
    for i, seg in enumerate(segs):
        length = seg["end"] - seg["start"] + trans[i][1]
        label = f"s{i}"
        if seg["source"] == "still":
            img = ROOT / seg["still"]
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{length:.3f}", "-i", str(img)]
            k = n_in
            n_in += 1
            fc.append(f"[{k}:v]split[{label}a][{label}b];"
                      f"[{label}a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:3,eq=brightness=-0.12[{label}bg];"
                      f"[{label}b]scale=w='{W}*(1.0+0.06*t/{length:.3f})':h=-2:eval=frame:flags=bicubic[{label}fg];"
                      f"[{label}bg][{label}fg]overlay=x='(W-w)/2':y='(H-h)/2'-60:shortest=1,fps={FPS},format=yuv420p,setsar=1,trim=duration={length:.3f}[{label}]")
        elif seg["source"] == "compare":
            ina, _ = take_input(v, seg["take"] + "a")
            inb, aud = take_input(v, seg["take"] + "b")
            inputs += ina + inb
            ka, kb = n_in, n_in + 1
            n_in += 2
            fc.append(f"[{ka}:v]scale={W}:{H}:flags=lanczos,setsar=1,fps={FPS},trim=duration={length:.3f},setpts=PTS-STARTPTS,crop={W // 2}:{H}:0:0[{label}l];"
                      f"[{kb}:v]scale={W}:{H}:flags=lanczos,setsar=1,fps={FPS},trim=duration={length:.3f},setpts=PTS-STARTPTS,crop={W // 2}:{H}:{W // 2}:0[{label}r];"
                      f"[{label}l][{label}r]hstack,drawbox=x={W // 2 - 2}:y=0:w=4:h={H}:color=white@0.85:t=fill,format=yuv420p[{label}]")
            if aud:
                inputs += ["-i", str(aud)]
                audio_parts.append((n_in, seg["start"], length))
                n_in += 1
        else:
            inv, aud = take_input(v, seg["take"])
            inputs += inv
            k = n_in
            n_in += 1
            fc.append(f"[{k}:v]scale={W}:{H}:flags=lanczos,setsar=1,fps={FPS},trim=duration={length:.3f},setpts=PTS-STARTPTS,format=yuv420p[{label}]")
            if aud:
                inputs += ["-i", str(aud)]
                audio_parts.append((n_in, seg["start"], length))
                n_in += 1
    # the transitions: each starts at its segment's end, the next take already running
    cur = "s0"
    for i in range(1, len(segs)):
        name, d = trans[i - 1]
        out = f"x{i}"
        fc.append(f"[{cur}][s{i}]xfade=transition={name}:duration={d:.4f}:offset={segs[i - 1]['end']:.4f}[{out}]")
        cur = out
    ass = (OUT / "Captions" / f"{v['id']}.ass").as_posix().replace(":", "\\:")
    fonts = FONT_DIR.replace(":", "\\:")
    fc.append(f"[{cur}]trim=duration={tl['duration']:.3f},eq=contrast=1.035:saturation=1.06:gamma=0.99,"
              f"unsharp=5:5:0.25:5:5:0,vignette=angle=PI/5:mode=forward,"
              f"subtitles=filename='{ass}':fontsdir='{fonts}',format=yuv420p[vout]")
    # sound: the takes' own audio laid at their places, crossfaded at the cuts, loudness-normalised
    amix = []
    for j, (k, start, length) in enumerate(audio_parts):
        fc.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=duration={length:.3f},asetpts=PTS-STARTPTS,"
                  f"afade=t=in:d=0.12,afade=t=out:st={max(0.0, length - 0.25):.3f}:d=0.25,adelay={int(start * 1000)}|{int(start * 1000)}[a{j}]")
        amix.append(f"[a{j}]")
    vo = OUT / "Voiceovers" / f"{v['id']}.wav"
    fc.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={tl['duration']:.3f}[asil]")
    amix.append("[asil]")
    fc.append(f"{''.join(amix)}amix=inputs={len(amix)}:normalize=0:duration=longest,atrim=duration={tl['duration']:.3f}[game]")
    if vo.exists():
        inputs += ["-i", str(vo)]
        kvo = n_in
        n_in += 1
        fc.append(f"[{kvo}:a]aresample=48000,aformat=channel_layouts=stereo,adelay=300|300,asplit[vo1][vo2];"
                  f"[game][vo1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[duck];"
                  f"[duck][vo2]amix=inputs=2:normalize=0,atrim=duration={tl['duration']:.3f}[premix]")
        last = "premix"
    else:
        last = "game"
    fc.append(f"[{last}]loudnorm=I={LOUDNESS}:TP=-1.5:LRA=11,aresample=48000,afade=t=out:st={tl['duration'] - 0.4:.3f}:d=0.4[aout]")
    final = OUT / "FinalVideos" / f"{v['id']}_{slug(v['title'])}.mp4"
    final.parent.mkdir(parents=True, exist_ok=True)
    script = OUT / "Timelines" / f"{v['id']}_filter.txt"
    write(script, ";\n".join(fc))
    cmd = [ff, "-y", "-hide_banner", "-loglevel", "error"] + inputs + [
        "-/filter_complex", str(script), "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p",
        "-r", str(FPS), "-g", str(FPS), "-bf", "2", "-movflags", "+faststart", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", f"{tl['duration']:.3f}",
        "-metadata", f"title={C.GAME}: {v['title']}", "-metadata", "comment=Recorded in-game; see the description for the footage notes",
        str(final)]
    log(f"render {v['id']} -> {final.name}")
    rc = subprocess.call(cmd, cwd=str(OUT))
    if rc != 0:
        sys.exit(f"ERROR: render of {v['id']} failed (rc {rc}); filter in {script}")
    thumbnail(ff, v, final)
    storyboard_frames(ff, v, tl)
    write_storyboard(v, tl)
    write_camera_plan(v, takes_of(v))
    if master:
        log(f"render {v['id']}: 2160x3840 master")
        m = final.with_name(final.stem + "_master2160x3840.mp4")
        subprocess.call([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(final), "-vf", "scale=2160:3840:flags=lanczos",
                         "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "copy", str(m)])


def thumbnail(ff: str, v: dict, final: Path):
    """The cover: the chosen frame, a gentle lift, the title in the safe area."""
    out = OUT / "Thumbnails" / f"{v['id']}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    title = v["title"].upper()
    ass = OUT / "Thumbnails" / f"{v['id']}_title.ass"
    write(ass, f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: T,{FONT},104,&H00FFFFFF,&H00FFFFFF,&H00101010,&H96000000,1,0,0,0,100,100,0,0,1,7,5,2,{SAFE['left']},{W - SAFE['right']},{H - SAFE['bottom'] + 120},1
Style: L,{FONT},50,&H20FFFFFF,&H00FFFFFF,&H60101010,&H00000000,1,0,0,0,100,100,8,0,1,3,0,8,0,0,{SAFE['top'] + 20},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,0:00:10.00,T,,0,0,0,,{esc(wrap(title, 16))}
Dialogue: 0,0:00:00.00,0:00:10.00,L,,0,0,0,,{C.GAME.upper()}
""")
    a = ass.as_posix().replace(":", "\\:")
    fonts = FONT_DIR.replace(":", "\\:")
    subprocess.call([ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{v['thumb']:.2f}", "-i", str(final), "-frames:v", "1",
                     "-vf", f"eq=contrast=1.06:saturation=1.1:brightness=0.01,subtitles=filename='{a}':fontsdir='{fonts}'",
                     "-q:v", "2", str(out)])


def storyboard_frames(ff: str, v: dict, tl: dict):
    d = OUT / "Storyboards" / v["id"]
    d.mkdir(parents=True, exist_ok=True)
    final = OUT / "FinalVideos" / f"{v['id']}_{slug(v['title'])}.mp4"
    for seg in tl["segments"]:
        t = (seg["start"] + seg["end"]) / 2
        subprocess.call([ff, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(final), "-frames:v", "1",
                         "-vf", "scale=270:480", "-q:v", "4", str(d / f"{seg['index']:02d}.jpg")])


# ===================================================================== QA

def probe(final: Path) -> dict:
    fp = need_ffmpeg("ffprobe")
    out = subprocess.run([fp, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(final)],
                         capture_output=True, text=True)
    return json.loads(out.stdout or "{}")


def ff_stderr(ff: str, args: list[str]) -> str:
    return subprocess.run([ff, "-hide_banner", "-nostats"] + args, capture_output=True, text=True, errors="replace").stderr


def camera_checks(rows: list[dict], fps: int) -> dict:
    """Smoothness and clearance of a take's camera: speeds, accelerations and jerks of position and direction."""
    if len(rows) < 4:
        return {"frames": len(rows)}
    def ang(a, b):
        d = (b - a + 180) % 360 - 180
        return d
    pos = [(r["x"], r["y"], r["z"]) for r in rows]
    vel = [tuple((pos[i + 1][k] - pos[i][k]) * fps for k in range(3)) for i in range(len(pos) - 1)]
    acc = [math.dist(vel[i + 1], vel[i]) * fps for i in range(len(vel) - 1)]
    jerk = [abs(acc[i + 1] - acc[i]) * fps for i in range(len(acc) - 1)]
    yaw = [ang(rows[i]["yaw"], rows[i + 1]["yaw"]) * fps for i in range(len(rows) - 1)]
    pitch = [ang(rows[i]["pitch"], rows[i + 1]["pitch"]) * fps for i in range(len(rows) - 1)]
    angacc = [math.hypot(yaw[i + 1] - yaw[i], pitch[i + 1] - pitch[i]) * fps for i in range(len(yaw) - 1)]
    angacc_sorted = sorted(angacc)
    acc_sorted = sorted(acc)
    p99 = lambda xs: xs[min(len(xs) - 1, int(len(xs) * 0.99))] if xs else 0.0  # noqa: E731
    return {
        "frames": len(rows),
        "max_speed_mps": round(max(math.hypot(*v_) for v_ in vel), 3),
        "p99_accel_mps2": round(p99(acc_sorted), 3),
        "max_turn_dps": round(max(math.hypot(a, b) for a, b in zip(yaw, pitch)), 2),
        "p99_turn_accel_dps2": round(p99(angacc_sorted), 1),
        "min_clearance_m": round(min(r["clearance"] for r in rows), 3),
        "pops": sum(1 for a in acc if a > 60.0),
    }


def cmd_qa(args):
    ff = need_ffmpeg()
    summary = []
    for v in videos(args):
        rep = qa_video(ff, v)
        summary.append((v["id"], rep["verdict"], len(rep["fails"]), len(rep["warnings"])))
    write(OUT / "QAReports" / "summary.md", "# QA summary\n\n| Video | Verdict | Fails | Warnings |\n|---|---|---|---|\n" +
          "\n".join(f"| {a} | {b} | {c} | {d} |" for a, b, c, d in summary) + "\n")
    for row in summary:
        log("QA", *row)


def qa_video(ff: str, v: dict) -> dict:
    final = OUT / "FinalVideos" / f"{v['id']}_{slug(v['title'])}.mp4"
    fails, warns, info = [], [], {}
    if not final.exists():
        fails.append("final video missing (render first)")
        rep = {"id": v["id"], "verdict": "FAIL", "fails": fails, "warnings": warns, "info": info}
        write_json(OUT / "QAReports" / f"{v['id']}.json", rep)
        return rep
    p = probe(final)
    vs = next((s for s in p.get("streams", []) if s["codec_type"] == "video"), {})
    as_ = next((s for s in p.get("streams", []) if s["codec_type"] == "audio"), {})
    dur = float(p.get("format", {}).get("duration", 0))
    info["spec"] = {"codec": vs.get("codec_name"), "profile": vs.get("profile"), "size": f"{vs.get('width')}x{vs.get('height')}",
                    "fps": vs.get("r_frame_rate"), "pix_fmt": vs.get("pix_fmt"), "audio": as_.get("codec_name"),
                    "sample_rate": as_.get("sample_rate"), "duration": round(dur, 3), "bytes": final.stat().st_size}
    if vs.get("codec_name") != "h264": fails.append(f"video codec {vs.get('codec_name')} (h264 wanted)")
    if (vs.get("width"), vs.get("height")) != (W, H): fails.append(f"size {vs.get('width')}x{vs.get('height')}")
    if vs.get("r_frame_rate") != f"{FPS}/1": fails.append(f"frame rate {vs.get('r_frame_rate')}")
    if vs.get("pix_fmt") != "yuv420p": fails.append(f"pixel format {vs.get('pix_fmt')}")
    if as_.get("codec_name") != "aac": fails.append("no AAC audio")
    if abs(dur - 30.0) > 0.1: fails.append(f"duration {dur:.2f} s")
    # black and frozen pictures, loudness, exposure
    err = ff_stderr(ff, ["-i", str(final), "-vf", "blackdetect=d=0.25:pix_th=0.06,freezedetect=n=-55dB:d=1.2,signalstats,"
                         "metadata=mode=print:key=lavfi.signalstats.YAVG:file=-", "-af", "ebur128=peak=true", "-f", "null", "-"])
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)
    freezes = re.findall(r"freeze_start: ([\d.]+)", err)
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    peak = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)
    info["black"] = blacks
    info["frozen_from"] = freezes
    if blacks: warns.append(f"black stretches at {', '.join(b[0] for b in blacks)} s")
    if freezes: warns.append(f"near-still picture from {', '.join(freezes)} s (fine for a locked-off landscape; check)")
    if lufs:
        li = float(lufs[-1])
        info["loudness_lufs"] = li
        if abs(li - LOUDNESS) > 2.0: warns.append(f"loudness {li:.1f} LUFS (target {LOUDNESS})")
        if li < -40: warns.append("almost silent: the takes recorded little or no game sound")
    if peak:
        info["true_peak_dbfs"] = float(peak[-1])
        if float(peak[-1]) > -1.0: warns.append(f"true peak {peak[-1]} dBFS")
    yavg = [float(x) for x in re.findall(r"lavfi\.signalstats\.YAVG=([\d.]+)", err)]
    if not yavg:
        out = subprocess.run([ff, "-hide_banner", "-i", str(final), "-vf", "signalstats,metadata=mode=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"],
                             capture_output=True, text=True, errors="replace")
        yavg = [float(x) for x in re.findall(r"YAVG=([\d.]+)", out.stdout + out.stderr)]
    if yavg:
        per_s = [sum(yavg[i:i + FPS]) / len(yavg[i:i + FPS]) for i in range(0, len(yavg), FPS)]
        info["luma_per_second"] = [round(x, 1) for x in per_s]
        dark = [i for i, y in enumerate(per_s) if y < 22]
        bright = [i for i, y in enumerate(per_s) if y > 215]
        if dark: warns.append(f"dark seconds {dark} (mean luma < 22)")
        if bright: warns.append(f"blown seconds {bright} (mean luma > 215)")
    # the takes: director errors, camera smoothness and clearance, expected events
    tl = timeline(v)
    takes = {}
    for seg in tl["segments"]:
        if seg["source"] == "still":
            img = ROOT / seg["still"]
            if not img.exists(): fails.append(f"still missing: {seg['still']}")
            continue
        ids = [seg["take"]] if seg["source"] == "take" else [seg["take"] + "a", seg["take"] + "b"]
        for tid in ids:
            d = OUT / "RawFootage" / v["id"] / tid
            meta = json.loads((d / "take.json").read_text(encoding="utf-8")) if (d / "take.json").exists() else None
            rows = read_csv(d / "camera.csv") if (d / "camera.csv").exists() else []
            cam = camera_checks(rows, FPS)
            takes[tid] = {"meta": {k: meta.get(k) for k in ("frames", "quality", "map", "mapName", "hour", "weather", "species", "weight", "events", "minClearance", "error", "gpu")} if meta else None,
                          "camera": cam}
            if not meta:
                fails.append(f"{tid}: no take.json")
                continue
            if meta.get("error"): fails.append(f"{tid}: {meta['error']}")
            if cam.get("min_clearance_m", 1) < 0.03: warns.append(f"{tid}: camera within {cam['min_clearance_m']} m of a surface")
            if cam.get("pops", 0) > 0: warns.append(f"{tid}: {cam['pops']} camera jumps (acceleration > 60 m/s²)")
            if cam.get("p99_turn_accel_dps2", 0) > 2500: warns.append(f"{tid}: jerky turning (p99 {cam['p99_turn_accel_dps2']} °/s²)")
            shot = seg["shot"] or {}
            if shot.get("action") in ("fight", "bite_fight", "land") and not any("fish on" in e or "strike" in e or "hooked" in e for e in meta.get("events", [])):
                fails.append(f"{tid}: no fish was hooked in a fight shot")
            if shot.get("action") == "cast" and not any("cast" in e for e in meta.get("events", [])):
                warns.append(f"{tid}: the cast did not fire")
    # captions inside the safe area (the .ass file is laid out by SAFE; check the margins once more)
    ass = (OUT / "Captions" / f"{v['id']}.ass").read_text(encoding="utf-8")
    for m in re.finditer(r"\\pos\((\d+),(\d+)\)", ass):
        x, y = int(m.group(1)), int(m.group(2))
        if not (SAFE["left"] - 1 <= x <= SAFE["right"] + 1 and SAFE["top"] - 1 <= y <= SAFE["bottom"] + 1):
            fails.append(f"overlay at ({x}, {y}) outside the safe area")
    if "Wishlist" in ass: fails.append("Steam wishlist CTA without a Steam page")
    # contact sheet
    sheet = OUT / "QAReports" / f"{v['id']}_sheet.jpg"
    subprocess.call([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(final), "-vf", "fps=1/2,scale=216:384,tile=5x3:padding=6:color=0x202020",
                     "-frames:v", "1", "-q:v", "3", str(sheet)])
    verdict = "FAIL" if fails else "WARN" if warns else "PASS"
    rep = {"id": v["id"], "title": v["title"], "verdict": verdict, "fails": fails, "warnings": warns, "info": info, "takes": takes,
           "checked": dt.datetime.now().isoformat(timespec="seconds"), "final": final.name}
    write_json(OUT / "QAReports" / f"{v['id']}.json", rep)
    md = [f"# QA {v['id']} — {v['title']}: **{verdict}**", "", f"![sheet]({sheet.name})", "",
          "## Spec", "", "```", json.dumps(info.get("spec"), indent=1), "```", "",
          f"Loudness {info.get('loudness_lufs', '?')} LUFS, true peak {info.get('true_peak_dbfs', '?')} dBFS", "",
          "## Fails", ""] + [f"- {x}" for x in fails or ["none"]] + ["", "## Warnings", ""] + [f"- {x}" for x in warns or ["none"]] + \
         ["", "## Takes", "", "| Take | Map | Hour | Weather | Fish | Min clearance | Max speed | p99 turn accel | Events |", "|---|---|---|---|---|---|---|---|---|"]
    for tid, t in takes.items():
        m, c = t["meta"] or {}, t["camera"]
        md.append(f"| {tid} | {m.get('mapName', '?')} | {m.get('hour', 0):.2f} | {m.get('weather', '')} | {m.get('species') or ''} {m.get('weight') or ''} | "
                  f"{c.get('min_clearance_m', '?')} | {c.get('max_speed_mps', '?')} | {c.get('p99_turn_accel_dps2', '?')} | {'; '.join(m.get('events') or [])} |")
    write(OUT / "QAReports" / f"{v['id']}.md", "\n".join(md) + "\n")
    log(f"QA {v['id']}: {verdict} ({len(fails)} fails, {len(warns)} warnings)")
    return rep


# ===================================================================== package

def cmd_package(args):
    pkg = OUT / "SocialMediaPackage"
    pkg.mkdir(parents=True, exist_ok=True)
    rows = [["video", "title", "file", "thumbnail", "qa", "status"]]
    for v in videos(args):
        final = OUT / "FinalVideos" / f"{v['id']}_{slug(v['title'])}.mp4"
        d = pkg / v["id"]
        d.mkdir(parents=True, exist_ok=True)
        qa_path = OUT / "QAReports" / f"{v['id']}.json"
        qa = json.loads(qa_path.read_text(encoding="utf-8"))["verdict"] if qa_path.exists() else "not checked"
        if final.exists():
            shutil.copy2(final, d / final.name)
        for src in [OUT / "Thumbnails" / f"{v['id']}.jpg", OUT / "Captions" / f"{v['id']}.srt"]:
            if src.exists():
                shutil.copy2(src, d / src.name)
        write(d / "description_en.txt", f"{v['title']}\n\n{v['hook']}\n\n{v['desc_en']}\n\n{v['cta']}\n\n{' '.join(v['tags'])}\n")
        write(d / "description_pl.txt", f"{v['title']}\n\n{v['desc_pl']}\n\n{' '.join(v['tags'])}\n")
        write(d / "hashtags.txt", " ".join(v["tags"]) + "\n")
        write(d / "READ_ME_BEFORE_POSTING.txt",
              "Draft package. Nothing here has been published. Post only after the owner approves this video.\n"
              f"QA: {qa}. Footage: {footage_source(v)}\n" + (f"Substitution: {v['note']}\n" if v["note"] else ""))
        rows.append([v["id"], v["title"], final.name if final.exists() else "(not rendered)",
                     f"{v['id']}.jpg", qa, "draft - needs owner approval"])
    with open(pkg / "index.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    cal = OUT / "PublishingCalendar" / "calendar_30_days.csv"
    if cal.exists():
        shutil.copy2(cal, pkg / cal.name)
    log(f"package: {len(rows) - 1} videos in {pkg}")


# ===================================================================== all

def cmd_all(args):
    cmd_campaign(args)
    cmd_record(args)
    for v in videos(args):
        write_captions(v, timeline(v))
    cmd_voiceover(args)
    cmd_render(args)
    cmd_qa(args)
    cmd_package(args)


def cmd_captions(args):
    for v in videos(args):
        write_captions(v, timeline(v))
    log("captions written")


def cmd_storyboards(args):
    ff = ffmpeg_path()
    for v in videos(args):
        tl = timeline(v)
        final = OUT / "FinalVideos" / f"{v['id']}_{slug(v['title'])}.mp4"
        if ff and final.exists():
            storyboard_frames(ff, v, tl)
        write_storyboard(v, tl)
    log("storyboards written")


def cmd_camera_paths(args):
    for v in videos(args):
        write_camera_plan(v, takes_of(v))
    log("camera paths written")


def cmd_timelines(args):
    for v in videos(args):
        write_json(OUT / "Timelines" / f"{v['id']}.json", timeline(v))
        write_json(OUT / "Timelines" / f"{v['id']}_shots.json", shot_list(v, takes_of(v)))
    log("timelines written")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["campaign", "storyboards", "camera-paths", "timelines", "build", "record", "captions",
                                        "voiceover", "render", "qa", "package", "all"])
    ap.add_argument("--video", help="video id(s), comma separated")
    ap.add_argument("--all", action="store_true", help="every video (the default when --video and --pilots are absent)")
    ap.add_argument("--pilots", action="store_true", help="the three pilot videos")
    ap.add_argument("--shots", help="record only these take ids")
    ap.add_argument("--force", action="store_true", help="record takes again even when present")
    ap.add_argument("--master", action="store_true", help="2160x3840 takes and master files")
    ap.add_argument("--tts", choices=["none", "sapi"], default="none", help="voiceover: local Windows narration")
    args = ap.parse_args()
    {"campaign": cmd_campaign, "storyboards": cmd_storyboards, "camera-paths": cmd_camera_paths, "timelines": cmd_timelines,
     "build": cmd_build, "record": cmd_record, "captions": cmd_captions, "voiceover": cmd_voiceover, "render": cmd_render,
     "qa": cmd_qa, "package": cmd_package, "all": cmd_all}[args.command](args)


if __name__ == "__main__":
    main()

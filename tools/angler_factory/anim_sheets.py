"""Project Precision, the angler V0.5: frame sheets and short previews from the renders (Pillow + ffmpeg).

    python -I tools/angler_factory/anim_sheets.py SCENES_DIR RENDERS_DIR OUT_DIR [--ffmpeg PATH]

SCENES_DIR/plan.json (anim_preview.py) names each clip's rendered frames, which of them make the sheet and which the
preview; RENDERS_DIR/<clip>/<view>/<i:04d>.png are anim_render.py's pictures. Writes OUT_DIR/<clip>_sheet.png
(the sheet frames in a row per view, with the clip time under each) and OUT_DIR/<clip>.mp4 (front and side side by
side at the preview rate, H.264), and OUT_DIR/closeups_<clip>.png when hand close-ups were rendered.
"""
import argparse
import json
import os
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont


def font(size):
    for f in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenes")
    ap.add_argument("renders")
    ap.add_argument("out")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--thumb", type=int, default=300)
    a = ap.parse_args()
    plan = json.load(open(os.path.join(a.scenes, "plan.json")))
    os.makedirs(a.out, exist_ok=True)
    f_small, f_big = font(16), font(22)
    for clip, p in plan.items():
        root = os.path.join(a.renders, clip)
        if not os.path.isdir(root):
            continue
        views = [v for v in ("front", "side", "hands_left", "hands_below") if os.path.isdir(os.path.join(root, v))]
        # sheet: whole-figure views
        body_views = [v for v in views if v in ("front", "side")]
        T = a.thumb
        cols = len(p["sheet"])
        if body_views:
            sheet = Image.new("RGB", (cols * T, len(body_views) * T + 40 + 24), (245, 245, 242))
            d = ImageDraw.Draw(sheet)
            d.text((8, 8), f"{clip}", fill=(20, 20, 20), font=f_big)
            for r, v in enumerate(body_views):
                for c, i in enumerate(p["sheet"]):
                    fp = os.path.join(root, v, f"{i:04d}.png")
                    if os.path.exists(fp):
                        sheet.paste(Image.open(fp).convert("RGB").resize((T, T), Image.LANCZOS), (c * T, 40 + r * T))
            for c, i in enumerate(p["sheet"]):
                d.text((c * T + 6, 40 + len(body_views) * T + 3), f"t = {p['times'][i]:.2f} s", fill=(40, 40, 40),
                       font=f_small)
            sheet.save(os.path.join(a.out, f"{clip}_sheet.png"))
        close = [v for v in views if v.startswith("hands")]
        if close:
            sheet = Image.new("RGB", (cols * T, len(close) * T + 40), (245, 245, 242))
            d = ImageDraw.Draw(sheet)
            d.text((8, 8), f"{clip}: hands", fill=(20, 20, 20), font=f_big)
            for r, v in enumerate(close):
                for c, i in enumerate(p["sheet"]):
                    fp = os.path.join(root, v, f"{i:04d}.png")
                    if os.path.exists(fp):
                        sheet.paste(Image.open(fp).convert("RGB").resize((T, T), Image.LANCZOS), (c * T, 40 + r * T))
            sheet.save(os.path.join(a.out, f"closeups_{clip}.png"))
        # preview: front | side, labelled
        if body_views:
            tmp = tempfile.mkdtemp()
            try:
                for n, i in enumerate(p["preview"]):
                    ims = [Image.open(os.path.join(root, v, f"{i:04d}.png")).convert("RGB") for v in body_views
                           if os.path.exists(os.path.join(root, v, f"{i:04d}.png"))]
                    if not ims:
                        continue
                    w, h = ims[0].size
                    fr = Image.new("RGB", (w * len(ims), h), (0, 0, 0))
                    for k, im in enumerate(ims):
                        fr.paste(im, (k * w, 0))
                    ImageDraw.Draw(fr).text((10, 8), f"{clip}  t = {p['times'][i]:.2f} s", fill=(20, 20, 20),
                                            font=f_big)
                    fr.save(os.path.join(tmp, f"{n:04d}.png"))
                subprocess.run([a.ffmpeg, "-y", "-loglevel", "error", "-framerate", str(p["fps"]), "-i",
                                os.path.join(tmp, "%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                                os.path.join(a.out, f"{clip}.mp4")], check=True)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        print(f"[sheets] {clip}: views {views}")


if __name__ == "__main__":
    main()

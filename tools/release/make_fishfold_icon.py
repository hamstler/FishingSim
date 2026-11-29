"""The Fishfold icon from the logo (assets/branding/fishfold-logo.png): the golden perch alone on a rounded,
dark teal square like the old icon, written as tools/release/icon.png (256), icon.ico (16-256) and the player's icon
unity/Assets/Icon/icon.png (1024), plus the logo for the game's menu in unity/Assets/StreamingAssets/Branding.

    build/venv/Scripts/python.exe -I tools/release/make_fishfold_icon.py
"""
import os
import shutil
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logo = Image.open(os.path.join(ROOT, "assets", "branding", "fishfold-logo.png")).convert("RGBA")
W, H = logo.size

# the perch: the logo's left part up to the gap before the lettering
alpha = logo.getchannel("A")
cols = [any(alpha.getpixel((x, y)) > 40 for y in range(0, H, 3)) for x in range(W)]
x0 = cols.index(True)
x1 = x0
while x1 < W and (cols[x1] or any(cols[x1:x1 + 25])):
    x1 += 1
fish = logo.crop((x0, 0, x1, H))
fish = fish.crop(fish.getbbox())

S = 1024
icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
# rounded square, a vertical gradient from the old icon's slate teal to deep water
grad = Image.new("RGBA", (S, S))
top, bottom = (54, 92, 98), (16, 52, 56)
for y in range(S):
    t = y / (S - 1)
    c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,)
    ImageDraw.Draw(grad).line([(0, y), (S, y)], fill=c)
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle((24, 24, S - 24, S - 24), radius=190, fill=255)
icon.paste(grad, (0, 0), mask)
# a thin water line and soft rings under the fish
d = ImageDraw.Draw(icon)
d.line([(110, 690), (S - 110, 690)], fill=(220, 226, 222, 140), width=6)
for r, a in ((150, 90), (230, 55), (310, 30)):
    d.ellipse((S / 2 - r, 690 - r * 0.16, S / 2 + r, 690 + r * 0.16), outline=(220, 226, 222, a), width=5)
# the perch, scaled to the square's width, resting on the line
fw = int(S * 0.74)
fh = int(fish.height * fw / fish.width)
f = fish.resize((fw, fh), Image.LANCZOS)
icon.alpha_composite(f, ((S - fw) // 2, 690 - fh + int(fh * 0.12)))

os.makedirs(os.path.join(ROOT, "unity", "Assets", "Icon"), exist_ok=True)
icon.save(os.path.join(ROOT, "unity", "Assets", "Icon", "icon.png"))
icon.resize((256, 256), Image.LANCZOS).save(os.path.join(ROOT, "tools", "release", "icon.png"))
icon.save(os.path.join(ROOT, "tools", "release", "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
brand = os.path.join(ROOT, "unity", "Assets", "StreamingAssets", "Branding")
os.makedirs(brand, exist_ok=True)
shutil.copyfile(os.path.join(ROOT, "assets", "branding", "fishfold-logo.png"), os.path.join(brand, "fishfold-logo.png"))
print("icon and logo written")

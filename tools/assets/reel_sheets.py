"""Design sheets of the game's own reels from reel_designs.py's renders.

    python -I tools/assets/reel_sheets.py RENDER_DIR [OUT_DIR=docs/reel_designs]

RENDER_DIR holds <id>_{hero,side,front,top}.png (RGBA, a shadow catcher's shadow in the alpha) and <id>.json from
    blender -b --factory-startup --python tools/assets/reel_designs.py -- RENDER_DIR
Each picture is laid on a soft studio backdrop and saved as JPEG; index.html (Polish) shows every design with its
dimensions, colours, materials and what makes it our own. Only our own renders go into OUT_DIR: the manufacturers'
photos the designs were measured against stay in build/reel_refs (not in git).
"""
import html
import json
import os
import sys

import numpy as np
from PIL import Image

SRC = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "..", "docs", "reel_designs"))
VIEWS = ("hero", "side", "front", "top")

# what each design takes from the class and what is its own (the references: build/reel_refs/index.html)
OWN = {
    "hokuto_mizu": "Korpus-kropla z jednego łuku i ramiona rotora z prześwitem w kształcie liścia; granatowy pasek tylko na krawędzi rotora. "
                   "Z klasy: płytka szpula, I-gałka jak na rozmiarach 1000-2000.",
    "fjordline_fjell": "Otoczak bez kantów, pełne ramiona z jednym owalnym okienkiem, kremowa szpula i gałka na morskim grafitowym korpusie. "
                       "Z klasy: T-gałka, przedni hamulec.",
    "hokuto_kaiten": "Fazowany, kanciasty korpus, trzy trójkątne okienka w każdym ramieniu, sześć otworów w fartuchu, czerwone krawędzie. "
                     "Z klasy: frezowana aluminiowa szpula, okrągła gałka na 4000.",
    "fjordline_frispole": "Butelkowa zieleń z bursztynową dźwignią wolnego biegu i klipsem, głęboki fartuch. "
                          "Z klasy: tylna gałka i dźwignia wolnego biegu (jak każdy baitrunner).",
    "kaminari_longcast": "Rotor z przetłoczeniem-błyskawicą (otwory jak zygzak), stożkowy kołnierz, osiem otworów w długim fartuchu, żółty akcent. "
                         "Z klasy: długa płytka szpula (skok 30+ mm), duża gałka power.",
    "ironwood_titan": "Warsztatowy korpus z żebrami i miedzianymi śrubami, gruby kabłąk, gałka z orzecha. "
                      "Z klasy: duża metalowa szpula i gałka hamulca (sumowy).",
    "ostoja_klasyk": "Brąz kory z lnianym akcentem (barwy wędek Ostoja), proste pełne ramiona, szpula z tworzywa. "
                     "Z klasy: tani uniwersalny 3000.",
    "borealis_feeder": "Nocny granat z zielono-turkusową zorzą na pierścieniu pokrywy i klipsie, szpula z lekkim stożkiem. "
                       "Z klasy: szybki feederowy z klipsem żyłki.",
}
# which game model each design is meant to replace (assets/models/reels)
MODEL = {"hokuto_mizu": "small_hokuto", "fjordline_fjell": "small_fjordline", "hokuto_kaiten": "medium_hokuto",
         "fjordline_frispole": "baitrunner_fjordline", "kaminari_longcast": "baitrunner_kaminari", "ironwood_titan": "big_ironwood",
         "ostoja_klasyk": "(nowa seria)", "borealis_feeder": "(nowa seria)"}


def backdrop(w, h):
    """A studio sweep: lighter in the upper middle, darker to the edges and the bottom (sRGB 0..1)."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w - 0.5, y / h
    top, bottom = np.array([0.36, 0.375, 0.39]), np.array([0.14, 0.145, 0.15])
    grad = top[None, None, :] * (1 - v[..., None]) + bottom[None, None, :] * v[..., None]
    vignette = 1 - 0.35 * np.clip((u * 1.6) ** 2 + ((v - 0.45) * 1.4) ** 2, 0, 1)
    return grad * vignette[..., None]


def lay(path):
    im = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32) / 255.0
    rgb, a = im[..., :3], im[..., 3:4]
    out = rgb * a + backdrop(im.shape[1], im.shape[0]) * (1 - a)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))


def hexc(c):
    return "#%02x%02x%02x" % tuple(int(round(x * 255)) for x in c)


COLOUR_NAMES = {"body": "korpus", "rotor": "rotor", "spool": "szpula", "accent": "akcent", "knob": "gałka", "line": "żyłka",
                "bail": "kabłąk"}
DIM_NAMES = [("wound_d", "średnica nawoju"), ("spool_lip_d", "średnica kołnierza"), ("core_d", "średnica rdzenia"),
             ("winding_w", "szerokość nawoju"), ("stroke", "skok szpuli"), ("body_length", "długość korpusu"),
             ("body_width", "szerokość korpusu"), ("body_height", "wysokość korpusu"), ("foot_to_axis", "stopka od osi"),
             ("foot_length", "długość stopki"), ("crank_arm", "ramię korbki"), ("overall_length", "długość całkowita")]
KIND = {"spinning": "spinningowy", "feeder": "feederowy", "freespool": "z wolnym biegiem", "bigpit": "dalekorzutowy z wolnym biegiem",
        "heavy": "sumowy"}


def main():
    os.makedirs(OUT, exist_ok=True)
    designs = sorted(f[:-5] for f in os.listdir(SRC) if f.endswith(".json"))
    order = list(OWN)
    designs.sort(key=lambda k: order.index(k) if k in order else 99)
    cards = []
    for key in designs:
        info = json.load(open(os.path.join(SRC, key + ".json"), encoding="utf-8"))
        shots = []
        for v in VIEWS:
            p = os.path.join(SRC, f"{key}_{v}.png")
            if not os.path.exists(p):
                continue
            im = lay(p)
            if v != "hero":
                im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS)
            name = f"{key}_{v}.jpg"
            im.save(os.path.join(OUT, name), quality=88, optimize=True)
            shots.append((v, name))
        dims = info.get("dims_mm", {})
        rows = "".join(f"<tr><td>{html.escape(label)}</td><td>{dims[k]} mm</td></tr>" for k, label in DIM_NAMES if k in dims)
        colours = "".join(f'<span class="sw" style="background:{hexc(c)}"></span>{COLOUR_NAMES.get(n, n)} ' for n, c in info.get("colors", {}).items())
        hero = next((n for v, n in shots if v == "hero"), None)
        small = "".join(f'<figure><img src="{n}"><figcaption>{ {"side": "bok (strona korbki)", "front": "przód", "top": "od stopki"}.get(v, v)}</figcaption></figure>'
                        for v, n in shots if v != "hero")
        cards.append(f"""
<section class="card">
<h2>{html.escape(info.get('title', key))}</h2>
<p class="meta">{html.escape(info.get('brand', ''))} {html.escape(info.get('series', ''))} · rozmiar {info.get('size')} ·
{KIND.get(info.get('kind'), info.get('kind'))} · zastąpi model: <code>{MODEL.get(key, '')}</code></p>
{f'<img class="hero" src="{hero}">' if hero else ''}
<div class="views">{small}</div>
<div class="cols">
<div><h3>Pomysł</h3><p>{html.escape(info.get('idea', ''))}</p>
<h3>Kolory i wykończenie</h3><p>{colours}</p><p>{html.escape(info.get('notes', ''))}</p>
<h3>Co jest nasze</h3><p>{html.escape(OWN.get(key, ''))}</p></div>
<div><h3>Wymiary</h3><table>{rows}</table></div>
</div>
</section>""")
    page = f"""<!DOCTYPE html>
<html lang="pl"><head><meta charset="utf-8"><title>Kołowrotki Fishfold: karty projektowe</title>
<style>
body {{ font: 15px/1.5 system-ui, sans-serif; background: #15181b; color: #dde2e6; margin: 0; padding: 24px 40px; }}
h1 {{ font-size: 24px; margin: 0 0 6px; }} h2 {{ font-size: 20px; margin: 0 0 4px; color: #f0b84a; }}
h3 {{ font-size: 15px; margin: 14px 0 2px; color: #c8d0d6; }}
.card {{ background: #1d2226; border-radius: 10px; padding: 18px 22px; margin: 22px 0; }}
.meta {{ color: #9aa4ad; margin: 0 0 10px; }}
.hero {{ width: 100%; max-width: 1100px; border-radius: 6px; display: block; }}
.views {{ display: flex; gap: 10px; flex-wrap: wrap; margin: 10px 0; }}
.views figure {{ margin: 0; }} .views img {{ width: 340px; border-radius: 4px; display: block; }}
figcaption {{ color: #9aa4ad; font-size: 13px; }}
.cols {{ display: grid; grid-template-columns: 2fr 1fr; gap: 26px; }}
table {{ border-collapse: collapse; }} td {{ border-bottom: 1px solid #333a40; padding: 3px 10px 3px 0; }}
.sw {{ display: inline-block; width: 14px; height: 14px; border-radius: 3px; margin: 0 4px -2px 8px; border: 1px solid #555; }}
.rules {{ background: #1f2a22; border-left: 4px solid #6cbf7a; padding: 10px 14px; }}
</style></head><body>
<h1>Kołowrotki Fishfold: karty projektowe</h1>
<div class="rules"><b>Zasady.</b> Marki są wymyślone (Ostoja, Kaminari, Borealis, Ironwood, Hokuto, Fjordline). Bez logotypów, napisów
i oznaczeń rozmiaru na modelu. Z prawdziwych kołowrotków bierzemy tylko to, co wspólne dla klasy (układ mechanizmu, proporcje
szpuli do rozmiaru, rodzaj gałki, materiały); sylwetka korpusu, kształt ramion rotora, kolory i detale są nasze.
Rendery: headless Blender (tools/assets/reel_designs.py), proceduralne materiały PBR, światło studyjne HDRI Poly Haven
<i>studio_small_09</i> (CC0). Korbka kręci się do przodu, jak w grze.</div>
{''.join(cards)}
</body></html>"""
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page)
    print(f"SHEETS {len(cards)} designs -> {OUT}")


main()

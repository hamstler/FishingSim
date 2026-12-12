"""Project Precision, the angler V0.6: the game's photos for Codex with the coverage matrix's mandatory questions
(the extended control, 2026-12-12).

    python -I game_codex.py SHOTS_DIR REF_DIR OUT_DIR [--runs 2]
    python -I game_codex.py --scores OUT_DIR

SHOTS_DIR is the smoke's shots (build/local/shots_buildNN): angler_around_<pose>_000/045/090/180 (the player's body in
the third person: front, 3/4 front right, right side, back) and the first-person shots (angler_fp_*, angler_reel_close_*,
angler_fight_*); REF_DIR the user's reference (referencja_postawa_wedkarza: postawa_*, zarzut50_*). Every game pose gets
a sheet of its four sides over the reference's same four sides; the first-person shots a sheet of their own. Each of the
--runs folders (codex_G_1, codex_G_2, ...) holds the same sheets and prompt: codex_round.ps1 answers each, and --scores
averages the runs' "Qn: N/10" per sheet and question.
"""
import argparse
import glob
import json
import os
import re
import shutil

from PIL import Image, ImageDraw, ImageFont

POSES = {
    "hold": ("trzymanie wędki w gotowości (Hold, klip hold_idle)", "postawa"),
    "cast_back": ("rzut: szczyt zamachu w tył, ładowanie rzutu (Cast, cast_overhead_*)", "zarzut50"),
    "reel": ("zwijanie żyłki (Reel, klip reel_loop)", "postawa"),
    "fight": ("hol ryby (FightHold / zwijanie w holu)", "postawa"),
}
SIDES = (0, 45, 90, 180)
SIDE_NAMES = {0: "0° przód", 45: "45° prawy przód", 90: "90° prawy bok", 180: "180° tył"}

# the coverage matrix's rows marked "Codex" (KONTROLA_POKRYCIE.md): one mandatory question each
QUESTIONS = [
    ("Q1", "Łokcie (ujęcia 0° przód i 90° bok obok wzorca w tych samych kątach): czy ramiona wiszą prawie pionowo (≤ ~35° od pionu), "
           "z prawym łokciem przy boku tułowia, a lewym nisko przy ciele? Czy któryś łokieć jest odwiedziony w bok („skrzydełko”), "
           "wysunięty w przód przed tułów albo uniesiony ku barkowi? Odnieś się do zmierzonych kątów podanych niżej."),
    ("Q2", "Dłonie i kołowrotek względem ciała: czy kołowrotek i prawa dłoń są przy prawym biodrze/pasie (wzorzec: dłoń ~1,15 m nad "
           "ziemią, ~0,24 m pod barkiem, ~0,3 m przed klatką), a nie przy klatce piersiowej czy barku?"),
    ("Q3", "Wędka: kąt nad poziomem i kierunek (wzorzec przy trzymaniu ~14° nad poziomem, przed siebie; w zamachu ~35° od pionu w tył "
           "nad prawym barkiem)."),
    ("Q4", "Dolnik: czy dolnik wędki leży pod prawym przedramieniem (wzdłuż niego), a nie odstaje od ręki?"),
    ("Q5", "Barki: czy barki są opuszczone i rozluźnione (nie uniesione do uszu), symetryczne?"),
    ("Q6", "Tułów: czy tułów jest prosty, lekko pochylony w przód (w holu dopuszczalne odchylenie w tył), bez skrętu i bocznego "
           "przechyłu?"),
    ("Q7", "Głowa i szyja: czy wędkarz patrzy wzdłuż wędki na szczytówkę/żyłkę/spławik, z naturalnym ustawieniem szyi?"),
    ("Q8", "Nogi: rozstaw stóp (~0,45–0,5 m w przód i tył), przednia noga prawie prosta, kolana lekko ugięte, stopy na ziemi."),
    ("Q9", "Ciężar ciała: czy biodra są między stopami, a ciężar rozłożony wiarygodnie dla tej czynności?"),
    ("Q10", "Wolna ręka (gdy któraś dłoń nic nie trzyma): czy wisi luźno przy udzie? Jeśli obie dłonie trzymają sprzęt, napisz „nie "
            "dotyczy” i oceń 10."),
    ("Q11", "Dłonie na sprzęcie: prawa obejmuje rękojeść z jej prawej strony, kciuk na górze, nóżka kołowrotka między środkowym a "
            "serdecznym palcem; lewa ujmuje gałkę korbki kciukiem i palcem wskazującym z przeciwnych stron (opozycja kciuka)."),
    ("Q12", "Przenikania: palce w kołowrotku/rotorze/kabłąku, przedramię w kabłąku, ręce w tułowiu lub udach, rękaw przez kamizelkę, "
            "wędka lub żyłka przez ciało lub nogi, wędka w ziemi."),
    ("Q13", "Siatka: czy skóra i ubranie nie są rozciągnięte, zapadnięte ani poskręcane przy nadgarstkach, łokciach i barkach?"),
    ("Q14", "Widok z pierwszej osoby (arkusz fpp): czy wędka i dłonie są w kadrze czytelnie, dłonie trzymają sprzęt, kamera nie wchodzi "
            "w ręce ani w ciało, a obraz wygląda jak wędkarz patrzący na wodę? W arkuszach póz 3. osoby napisz „nie dotyczy” i oceń 10."),
    ("Q15", "Całość: jak wiarygodnie ta poza wygląda jako prawdziwy wędkarz w tej czynności, w porównaniu ze wzorcem?"),
]

PROMPT = """Przegląd postaci wędkarza w grze wędkarskiej (Unity HDRP). Oceniasz tylko obrazy, niczego nie uruchamiaj ani nie zmieniaj.

To są ZRZUTY Z GRY: ciało gracza (to samo ciało, które gracz widzi w pierwszej osobie) sfotografowane z zewnątrz w 3. osobie, w
kolejnych czynnościach. Każdy arkusz `gra_<poza>.jpg` ma u góry cztery ujęcia z gry (0° przód, 45° prawy przód, 90° prawy bok,
180° tył), a pod nimi wzorzec użytkownika w tych samych kątach (rysunek człowieka, który ma być wzorem dla całego ciała). Arkusz
`gra_fpp.jpg` pokazuje widok z pierwszej osoby (co widzi gracz).

Wzorzec (pomiary z widoku 90°, figura ~1,8 m):
- postawa: stopy ~0,45–0,5 m w przód i tył, przednia noga prawie pionowa, lekko ugięta; tułów prosty, lekko w przód; prawa dłoń na
  stopce kołowrotka ~1,15–1,2 m nad ziemią, ~0,3 m przed klatką piersiową, ~0,24 m pod barkiem; łokieć przy boku zgięty ~100°,
  przedramię prawie poziomo w przód; wędka ~14° nad poziomem, dolnik pod przedramieniem; lewa dłoń na korbce, lewy łokieć nisko;
- zarzut 50 %: wędka ~35° od pionu w tył nad prawym barkiem, dłonie na wysokości głowy, lewa dłoń wspiera dolnik, kolana ugięte.

Arkusze:
{sheets}
{angles}

Dla KAŻDEGO arkusza odpowiedz na WSZYSTKIE pytania obowiązkowe, każde w osobnej linii w formacie
`Qn: N/10 — uzasadnienie (kąt, część ciała, kierunek i wielkość poprawki)`. Ocena 8/10 i więcej tylko wtedy, gdy w tym punkcie
nic nie odbiega wyraźnie od wzorca ani od reguł. Nie pomijaj pytań; gdy pytanie nie dotyczy arkusza, napisz „nie dotyczy” i oceń 10.

Pytania obowiązkowe:
{questions}

Format odpowiedzi:
## gra_<poza>
Q1: N/10 — ...
...
Q15: N/10 — ...
Najważniejsze poprawki: ...

Pisz po polsku, zwięźle.
"""


def crop_mid(path, w=520, h=600):
    im = Image.open(path).convert("RGB")
    W, H = im.size
    im = im.crop((int(W * 0.28), int(H * 0.02), int(W * 0.72), int(H * 0.98)))
    im.thumbnail((w, h))
    return im


def crop_ref(path, w, h):
    """The reference figure cut out of its empty studio (the figure, rod and turntable fill the tile)."""
    import numpy as np
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(int)
    bg = a[2, 2]
    mask = np.abs(a - bg).sum(2) > 24
    ys, xs = np.where(mask)
    if len(xs):
        pad = 12
        im = im.crop((max(0, xs.min() - pad), max(0, ys.min() - pad), min(im.width, xs.max() + pad), min(im.height, ys.max() + pad)))
    im.thumbnail((w, h))
    return im


def make(shots, ref, out, runs, angles=""):
    font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 24)
    bold = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 30)
    sheets = []
    tmp = os.path.join(out, "_sheets")
    os.makedirs(tmp, exist_ok=True)
    for pose, (title, refset) in POSES.items():
        files = [os.path.join(shots, f"angler_around_{pose}_{d:03d}.png") for d in SIDES]
        if not all(os.path.exists(f) for f in files):
            print("missing", pose)
            continue
        tw, th = 520, 640
        sheet = Image.new("RGB", (4 * tw, 2 * th + 60), "white")
        dr = ImageDraw.Draw(sheet)
        dr.text((12, 10), f"gra: {title}  |  dół: wzorzec ({refset})", fill=(20, 20, 20), font=bold)
        for i, d in enumerate(SIDES):
            im = crop_mid(files[i], tw, th - 34)
            sheet.paste(im, (i * tw + (tw - im.width) // 2, 60 + 34))
            dr.text((i * tw + 8, 62), f"GRA {SIDE_NAMES[d]}", fill=(160, 20, 20), font=font)
            rp = os.path.join(ref, f"{refset}_{d:03d}.png")
            if os.path.exists(rp):
                r = crop_ref(rp, tw, th - 34)
                sheet.paste(r, (i * tw + (tw - r.width) // 2, 60 + th + 34))
            dr.text((i * tw + 8, 62 + th), f"WZORZEC {SIDE_NAMES[d]}", fill=(20, 20, 160), font=font)
        p = os.path.join(tmp, f"gra_{pose}.jpg")
        sheet.save(p, quality=88)
        sheets.append((p, f"{title}: 4 ujęcia z gry nad wzorcem"))
    fpp = [f for f in sorted(glob.glob(os.path.join(shots, "angler_fp_*.png"))) + sorted(glob.glob(os.path.join(shots, "angler_fight_*.png")))
           + sorted(glob.glob(os.path.join(shots, "angler_reel_close_*.png"))) if "_side" not in os.path.basename(f)][:8]
    if fpp:
        tw, th = 800, 450
        cols = 2
        rows = (len(fpp) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tw, rows * (th + 36) + 50), "white")
        dr = ImageDraw.Draw(sheet)
        dr.text((12, 8), "gra: widok z pierwszej osoby", fill=(20, 20, 20), font=bold)
        for k, f in enumerate(fpp):
            im = Image.open(f).convert("RGB").resize((tw, th))
            x, y = (k % cols) * tw, 50 + (k // cols) * (th + 36)
            sheet.paste(im, (x, y + 32))
            dr.text((x + 8, y + 2), os.path.splitext(os.path.basename(f))[0], fill=(20, 20, 20), font=font)
        p = os.path.join(tmp, "gra_fpp.jpg")
        sheet.save(p, quality=88)
        sheets.append((p, "widok z pierwszej osoby: " + ", ".join(os.path.splitext(os.path.basename(f))[0] for f in fpp)))
    listing = "\n".join(f"- `{os.path.basename(p)}`: {d}" for p, d in sheets)
    qs = "\n".join(f"- {k}: {q}" for k, q in QUESTIONS)
    for k in range(1, runs + 1):
        d = os.path.join(out, f"codex_G_{k}")
        os.makedirs(d, exist_ok=True)
        for f in glob.glob(os.path.join(d, "*.jpg")):
            os.remove(f)
        for p, _ in sheets:
            shutil.copy2(p, d)
        open(os.path.join(d, "prompt.md"), "w", encoding="utf-8").write(
            PROMPT.replace("{sheets}", listing).replace("{questions}", qs).replace("{angles}", angle_text(angles)))
    print(f"[game_codex] {len(sheets)} sheets x {runs} runs -> {out}")


def angle_text(path):
    """The measured arm angles for Q1 (anim_qa.json of the angle rule, v06 round 41), or nothing."""
    if not path or not os.path.exists(path):
        return ""
    q = json.load(open(path, encoding="utf-8"))
    rows = []
    for k, v in q.get("clips", q).items():
        h = v.get("height") if isinstance(v, dict) else None
        if h and "upperarm_vertical_deg" in h:
            a, d = h["upperarm_vertical_deg"], h["elbow_side_cm"]
            rows.append(f"| {k} | {a['l']:.0f}° | {a['r']:.0f}° | {d['l']:.1f} cm | {d['r']:.1f} cm |")
    if not rows:
        return ""
    return ("\nZmierzone w klipach, najgorsza klatka (reguła: ramię ≤ 35° od pionu, łokieć ≤ 12 cm od boku tułowia):\n\n"
            "| klip | ramię L od pionu | ramię P od pionu | łokieć L od boku | łokieć P od boku |\n|---|---|---|---|---|\n"
            + "\n".join(rows) + "\n")


def scores(out):
    runs = sorted(glob.glob(os.path.join(out, "codex_G_*", "codex_answer.md")))
    tab = {}
    for f in runs:
        sheet = None
        for line in open(f, encoding="utf-8"):
            m = re.match(r"^#+\s*(gra_\w+)", line.strip())
            if m:
                sheet = m.group(1)
                continue
            m = re.match(r"^\W*(Q\d+)\W*:?\s*(\d+(?:[.,]\d+)?)\s*/\s*10", line.strip())
            if m and sheet:
                tab.setdefault(sheet, {}).setdefault(m.group(1), []).append(float(m.group(2).replace(",", ".")))
    res = {s: {q: round(sum(v) / len(v), 2) for q, v in qs.items()} for s, qs in tab.items()}
    # every sheet must answer every mandatory question in every run: a missing answer counts as 0 in that run
    sheets = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(out, "codex_G_1", "gra_*.jpg")))
    missing = []
    for s in sheets:
        for k, _ in QUESTIONS:
            got = tab.get(s, {}).get(k, [])
            if len(got) < len(runs):
                missing.append(f"{s} {k} ({len(got)}/{len(runs)})")
                res.setdefault(s, {})[k] = round(sum(got) / max(len(runs), 1), 2)
    low = sorted(((v, s, q) for s, qs in res.items() for q, v in qs.items()))
    low = sorted(((v, s, q) for s, qs in res.items() for q, v in qs.items()))
    if missing:
        print("[game_codex] missing answers (counted as 0): " + ", ".join(missing))
    json.dump(dict(runs=len(runs), scores=res, missing=missing), open(os.path.join(out, "game_codex_scores.json"), "w", encoding="utf-8"), indent=1)
    print(f"[game_codex] {len(runs)} runs; under 8: {sum(1 for v, _, _ in low if v < 8)} of {len(low)}")
    for s, qs in res.items():
        print(f"  {s}: " + " ".join(f"{q} {v:g}" for q, v in sorted(qs.items(), key=lambda x: int(x[0][1:]))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--scores", default="")
    ap.add_argument("--angles", default="", help="anim_qa.json with the angle rule's measures, quoted for Q1")
    a = ap.parse_args()
    if a.scores:
        scores(a.scores)
    else:
        make(a.paths[0], a.paths[1], a.paths[2], a.runs, a.angles)


if __name__ == "__main__":
    main()

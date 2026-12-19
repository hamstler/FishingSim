"""Fetch the angler's CC0 sources from Poly Haven (https://polyhaven.com, CC0: free for any use, also commercial).

    python -I tools/angler_factory/fetch_polyhaven.py OUT_DIR

Downloads the files listed in SOURCES unchanged (no conversion) into OUT_DIR/<id>/ (kept outside the repository, like
the MakeHuman pack), with info.json: name, authors, real size, licence, source page, every file's URL, size and md5
as Poly Haven lists them. A file already present with the listed size is not fetched again. Approved by the user on
2026-12-09 (about 182 MB).
"""
import hashlib
import json
import os
import sys
import urllib.request

API = "https://api.polyhaven.com"
UA = {"User-Agent": "angler-factory-fetch/1.0"}
# id -> [(map, resolution, format)]; what each one is for is in docs/FishingEquipmentFactory/ANGLER_PLAN.md (V0.3)
SOURCES = {
    "rough_linen": [("Diffuse", "4k", "jpg"), ("nor_gl", "4k", "jpg"), ("Rough", "4k", "jpg"), ("AO", "4k", "jpg")],
    "book_pattern": [("col1", "4k", "jpg"), ("nor_gl", "4k", "jpg"), ("Rough", "4k", "jpg"), ("AO", "4k", "jpg")],
    "denim_fabric_05": [("Diffuse", "4k", "jpg"), ("nor_gl", "4k", "jpg"), ("Rough", "4k", "jpg"), ("AO", "4k", "jpg")],
    "brown_leather": [("Diffuse", "4k", "jpg"), ("nor_gl", "4k", "jpg"), ("Rough", "4k", "jpg"), ("AO", "4k", "jpg")],
    "resting_place": [("hdri", "2k", "hdr")],
    "lilienstein": [("hdri", "2k", "hdr")],
}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        return r.read()


def main(out):
    total = 0
    for aid, wanted in SOURCES.items():
        info = json.loads(get(f"{API}/info/{aid}"))
        files = json.loads(get(f"{API}/files/{aid}"))
        folder = os.path.join(out, aid)
        os.makedirs(folder, exist_ok=True)
        rec = {"id": aid, "name": info.get("name"), "authors": info.get("authors"),
               "dimensions_mm": info.get("dimensions"), "licence": "CC0 1.0 (Poly Haven)",
               "source": f"https://polyhaven.com/a/{aid}", "files": []}
        for m, res, fmt in wanted:
            f = files[m][res][fmt]
            name = os.path.basename(f["url"])
            path = os.path.join(folder, name)
            if not (os.path.exists(path) and os.path.getsize(path) == f["size"]):
                data = get(f["url"])
                if f.get("md5") and hashlib.md5(data).hexdigest() != f["md5"]:
                    sys.exit(f"md5 mismatch: {f['url']}")
                with open(path, "wb") as fh:
                    fh.write(data)
            total += f["size"]
            rec["files"].append({"map": m, "res": res, "file": name, "url": f["url"], "size": f["size"],
                                 "md5": f.get("md5")})
            print(f"{aid}: {name} {f['size'] / 1e6:.1f} MB")
        with open(os.path.join(folder, "info.json"), "w", encoding="utf-8") as fh:
            json.dump(rec, fh, indent=1, ensure_ascii=False)
    print(f"total {total / 1e6:.1f} MB in {out}")


if __name__ == "__main__":
    main(sys.argv[1])

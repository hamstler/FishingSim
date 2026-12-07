"""The far land round each fishery: Copernicus DEM GLO-30 over a wide square round the pier, for the backdrop.

Run with a GDAL python (QGIS: o4w_env.bat, then python tools/terrain/far_dem.py [ids]). Needs build/terrain/<id>/report.json
from real_lake.py (the pier's projected position, the water level, the EPSG).

Writes unity/Assets/StreamingAssets/Terrain/<id>/far.ffh:
  "FFF1", int xMin, int zMin, int step, int width, int height (metres from the pier, real scale, +Z north),
  then width x height little-endian floats (rows from the south): height over the lake's water level in metres.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
from osgeo import gdal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_lake as rl  # noqa: E402

HALF = 17000   # metres each way from the pier (the backdrop reaches 14 km in the game at scale ~0.84)
STEP = 40


def far(fid):
    work = rl.ROOT / "build" / "terrain" / fid
    rep = json.loads((work / "report.json").read_text(encoding="utf-8"))
    if rep.get("turn_deg", 0):
        raise SystemExit(f"{fid}: turned cuts are not handled")
    epsg, (pe, pn), level = rep["epsg"], rep["pier_epsg"], rep["water_level_m"]
    bounds = (pe - HALF, pn - HALF, pe + HALF, pn + HALF)
    lo0, la0, lo1, la1 = rl.lonlat_box(bounds, epsg)
    urls = []
    import math
    for lat in range(int(math.floor(la0)), int(math.floor(la1)) + 1):
        for lon in range(int(math.floor(lo0)), int(math.floor(lo1)) + 1):
            name = f"Copernicus_DSM_COG_10_{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00_DEM"
            urls.append(f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif")
    gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
    # tiles missing over the open sea are simply absent from the bucket: keep the ones that open
    urls = [u for u in urls if gdal.Open(u) is not None]
    vrt = gdal.BuildVRT(str(work / "far.vrt"), urls)
    vrt = None
    out = work / "far.tif"
    gdal.Warp(str(out), str(work / "far.vrt"), dstSRS=f"EPSG:{epsg}", outputBounds=bounds, xRes=STEP, yRes=STEP,
              resampleAlg="average", outputType=gdal.GDT_Float32, dstNodata=-9999)
    a = gdal.Open(str(out)).ReadAsArray().astype(np.float32)[::-1].copy()
    a[a < -1000] = np.nan
    # no data = the sea (absent tiles): at the water level of the sea, i.e. 0 m over the geoid
    a = np.where(np.isfinite(a), a, 0.0) - level
    h, w = a.shape
    dst = rl.ROOT / "unity" / "Assets" / "StreamingAssets" / "Terrain" / fid / "far.ffh"
    with dst.open("wb") as f:
        f.write(struct.pack("<4siiiii", b"FFF1", -HALF, -HALF, STEP, w, h))
        f.write(np.ascontiguousarray(a).astype("<f4").tobytes())
    print(f"{fid}: {len(urls)} tile(s), {w}x{h}, {a.min():.0f}..{a.max():.0f} m over the water")


if __name__ == "__main__":
    ids = sys.argv[1:] or sorted(p.parent.name for p in (rl.ROOT / "build" / "terrain").glob("*/report.json"))
    for fid in ids:
        far(fid)

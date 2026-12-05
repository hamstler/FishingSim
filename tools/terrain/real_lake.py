"""A fishery's terrain 1:1 from real geodata (the standard of docs/FISHFOLD_PLAN_TOPOGRAFII.md, after Codex's Walden
Pond prototype): run with QGIS's Python (GDAL, numpy, scipy):

    "C:\\Program Files\\QGIS 4.2.3\\bin\\o4w_env.bat" && python tools/terrain/real_lake.py <fishery> [--work DIR]

For the fishery's entry in LAKES:
- the land: a 1 m digital terrain model (national LiDAR) cut to the chosen rectangle (the playable area plus Lake's
  35 m forest margin);
- the water: the lake's surface level from the model's flat water, the mask = cells at that level inside ESA
  WorldCover's water (10 m), the largest piece;
- the bottom: estimated where no open sonar survey exists (documented in sources.md): each basin's known greatest
  depth reached away from the shore through a steep littoral slope, shallower round islands;
- habitats (FFH2: forest, sand, wet) from ESA WorldCover 2021 (trees, wetland, herbaceous by the water) and the shore;
- the start: the angler's pier at the game's origin on a shore with the water to -Z (Codex's search: a short gentle
  bank with deep enough water a few metres out), the lake's north up (+Z);
writes unity/Assets/StreamingAssets/Terrain/<fishery>/surface.ffh, build/terrain/<fishery>/ (GeoTIFFs for QGIS,
a preview) and docs/terrain/<fishery>.md (sources, licences, what is measured and what is estimated), and prints the
game positions of the named places (for the fishery's Landmarks / HolePos).
"""
import argparse
import json
import math
import struct
import urllib.request
from pathlib import Path

import numpy as np
from osgeo import gdal, osr
from scipy import ndimage

gdal.UseExceptions()
osr.UseExceptions()
ROOT = Path(__file__).resolve().parents[2]
UA = {"User-Agent": "Fishfold-terrain-fetch/1.0"}
MARGIN = 35  # Lake.ForestMargin

LAKES = {
    # Bellcliff Lake <- Lake Bled (Slovenia): the island with its church, the castle on its cliff, the western basin.
    "jezioro": dict(
        name="Lake Bled (Blejsko jezero), Slovenija",
        epsg=3794,                                   # D96/TM
        bounds=(428850, 135750, 431450, 137200),     # W, S, E, N in metres: the whole lake with its shores
        step=2,                                      # the game's grid in metres (the raster's 2049 samples a side)
        dem="arso",                                  # ARSO LiDAR DMR 1 m, 1 km tiles
        worldcover="N45E012",
        basins=[  # (E, N, greatest depth m, reach m): each basin's depth fades in towards its centre
            (429520, 136250, 30.6, 260.0),           # the western basin (the lake's deepest, 30.6 m)
            (430560, 136420, 25.0, 300.0),           # the eastern basin (shallower)
        ],
        slope=38.0,                                  # m from the shore to reach ~2/3 of the depth (steep sides)
        island_ridge=140.0,                          # m: the shallows round the island
        places={"island": (429985, 136235), "castle": (430779, 137060)},
        sources=[
            ("Model terenu: ARSO, LiDAR DMR 1 m (Ministrstvo za okolje, podnebje in energijo, Agencija RS za okolje)",
             "https://gis.arso.gov.si/evode/", "CC BY 4.0"),
            ("Pokrycie terenu: ESA WorldCover 10 m 2021 v200", "https://esa-worldcover.org", "CC BY 4.0"),
            ("Model terenu poza kaflami LiDAR: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH"
             " 2014-2018, w ramach programu Copernicus UE i ESA", "https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model",
             "licencja Copernicus DEM (wolne użycie z podaniem źródła)"),
            ("Głębokość maksymalna 30,6 m i podział na dwie misy", "https://en.wikipedia.org/wiki/Lake_Bled", "wiedza ogólna"),
        ],
    ),
}


def fetch(url, path):
    if path.exists() and path.stat().st_size > 0:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        path.write_bytes(r.read())
    return path


def arso_tiles(bounds, work):
    """ARSO's 1 km DMR tiles (TM1_<E km>_<N km>.asc, block b_36 round Bled; other blocks are found by trying)."""
    w, s, e, n = bounds
    files = []
    for ek in range(int(w // 1000), int(math.ceil(e / 1000))):
        for nk in range(int(s // 1000), int(math.ceil(n / 1000))):
            name = f"TM1_{ek}_{nk}.asc"
            path = work / "dem" / name
            if not path.exists():
                for block in [36] + [b for b in range(10, 46) if b != 36]:
                    try:
                        fetch(f"http://gis.arso.gov.si/lidar/dmr1/b_{block}/D96TM/{name}", path)
                        break
                    except Exception:
                        continue
            if path.exists():
                # the tiles are "E;N;Z" point lists on the metre grid: made a GeoTIFF once (GDAL's XYZ reader crawls)
                tif = path.with_suffix(".tif")
                if not tif.exists():
                    pts = np.loadtxt(path, delimiter=";", dtype=np.float64)
                    e0, n0 = ek * 1000, nk * 1000
                    grid = np.full((1000, 1000), -9999.0, np.float32)
                    ix = np.clip(np.round(pts[:, 0] - e0).astype(int), 0, 999)
                    iy = np.clip(np.round(pts[:, 1] - n0).astype(int), 0, 999)
                    grid[999 - iy, ix] = pts[:, 2]
                    ds = gdal.GetDriverByName("GTiff").Create(str(tif), 1000, 1000, 1, gdal.GDT_Float32, ["COMPRESS=DEFLATE"])
                    ds.SetGeoTransform((e0 - 0.5, 1, 0, n0 + 1000 - 0.5, 0, -1))
                    ds.GetRasterBand(1).SetNoDataValue(-9999.0)
                    ds.GetRasterBand(1).WriteArray(grid)
                    ds.FlushCache()
                    ds = None
                files.append(str(tif))
    return files


def warp(src, bounds, epsg, work, name, resample="bilinear", srs=None, nodata=None):
    w, s, e, n = bounds
    out = work / name
    gdal.Warp(str(out), src, dstSRS=f"EPSG:{epsg}", srcSRS=srs, outputBounds=(w, s, e, n), xRes=1, yRes=1,
              resampleAlg=resample, outputType=gdal.GDT_Float32, creationOptions=["COMPRESS=DEFLATE", "TILED=YES"],
              dstNodata=nodata)
    a = gdal.Open(str(out)).ReadAsArray().astype(np.float32)
    return a[::-1].copy()   # rows from the south (row 0 = the southern edge, as the game's +Z)


def copernicus(bounds, epsg, work):
    """Copernicus DEM GLO-30 (AWS open data) over the cut, at 1 m (bilinear), NaN where it has nothing."""
    w, s, e, n = bounds
    src, dst = osr.SpatialReference(), osr.SpatialReference()
    src.ImportFromEPSG(epsg)
    dst.ImportFromEPSG(4326)
    src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    t = osr.CoordinateTransformation(src, dst)
    lons, lats = zip(*[t.TransformPoint(x, y)[:2] for x in (w, e) for y in (s, n)])
    urls = []
    for lat in range(int(math.floor(min(lats))), int(math.floor(max(lats))) + 1):
        for lon in range(int(math.floor(min(lons))), int(math.floor(max(lons))) + 1):
            name = f"Copernicus_DSM_COG_10_{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00_DEM"
            urls.append(f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif")
    vrt = gdal.BuildVRT(str(work / "cop.vrt"), urls)
    vrt = None
    a = warp(str(work / "cop.vrt"), bounds, epsg, work, "copernicus_1m.tif", nodata=-9999)
    a[a < -100] = np.nan
    return a


def write_tif(path, a, bounds, epsg):
    w, s, e, n = bounds
    ds = gdal.GetDriverByName("GTiff").Create(str(path), a.shape[1], a.shape[0], 1, gdal.GDT_Float32,
                                              ["COMPRESS=DEFLATE", "TILED=YES"])
    ds.SetGeoTransform((w, 1, 0, n, 0, -1))
    sr = osr.SpatialReference()
    sr.ImportFromEPSG(epsg)
    ds.SetProjection(sr.ExportToWkt())
    ds.GetRasterBand(1).WriteArray(a[::-1])
    ds.FlushCache()


def smooth_step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fishery")
    ap.add_argument("--work", type=Path)
    a = ap.parse_args()
    lake = LAKES[a.fishery]
    work = a.work or ROOT / "build" / "terrain" / a.fishery
    work.mkdir(parents=True, exist_ok=True)
    bounds, epsg = lake["bounds"], lake["epsg"]
    w, s, e, n = bounds

    # ---- the land
    tiles = arso_tiles(bounds, work)
    if not tiles:
        raise SystemExit("no DEM tiles")
    vrt = gdal.BuildVRT(str(work / "dem.vrt"), tiles, srcNodata=-9999, VRTNodata=-9999)
    vrt = None
    dem = warp(str(work / "dem.vrt"), bounds, epsg, work, "dem_1m.tif", srs=f"EPSG:{epsg}", nodata=-9999)
    dem[dem < -100] = np.nan
    lidar_share = float(np.isfinite(dem).mean())
    if lidar_share < 1.0:
        # tiles the national service did not give: Copernicus GLO-30 there, levelled to the LiDAR on their common cells
        cop = copernicus(bounds, epsg, work)
        # 30 m cells of a surface model (tree tops included): smoothed into rolling ground
        holes = ~np.isfinite(cop)
        if holes.any():
            cop = cop[tuple(ndimage.distance_transform_edt(holes, return_distances=False, return_indices=True))]
        cop = ndimage.gaussian_filter(cop, 14.0)
        both = np.isfinite(dem) & np.isfinite(cop)
        if both.any():
            cop += float(np.median(dem[both] - cop[both]))
        gap = ~np.isfinite(dem)
        # a soft seam: the coarse model blended in over 30 m beside the LiDAR
        near, idx = ndimage.distance_transform_edt(gap, return_indices=True)
        edge = dem[tuple(idx)]                       # the nearest LiDAR height
        t = np.clip(near / 40.0, 0, 1)
        dem = np.where(gap, edge * (1 - t) + cop * t, dem)
        print(f"DEM: LiDAR {lidar_share * 100:.0f} %, the rest Copernicus GLO-30")
    if np.isnan(dem).any():
        idx = ndimage.distance_transform_edt(np.isnan(dem), return_distances=False, return_indices=True)
        dem = dem[tuple(idx)]

    # ---- land cover (ESA WorldCover, 10 m, read windowed straight from its cloud-optimised GeoTIFF)
    wc_url = f"/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{lake['worldcover']}_Map.tif"
    gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
    cover = warp(wc_url, bounds, epsg, work, "worldcover_1m.tif", resample="near")

    # ---- the water: the level of the flat water inside WorldCover's lake, the largest connected piece
    wc_water = ndimage.binary_erosion(cover == 80, iterations=12)
    level = float(np.median(dem[wc_water]))
    water = (dem <= level + 0.25) & ndimage.binary_dilation(cover == 80, iterations=8)
    water = ndimage.binary_opening(water, iterations=2)
    labels, count = ndimage.label(water)
    sizes = ndimage.sum(water, labels, range(1, count + 1))
    water = labels == (1 + int(np.argmax(sizes)))
    water = ndimage.binary_fill_holes(water) & ~(ndimage.binary_fill_holes(water) & (dem > level + 0.6))  # keep islands
    inside = ndimage.distance_transform_edt(water)
    outside = ndimage.distance_transform_edt(~water)
    shore = (inside - outside).astype(np.float32)
    shore -= np.sign(shore) * 0.5

    # ---- the bottom (estimated): each basin's depth, reached through a steep littoral slope, shallower by islands
    rows, cols = np.mgrid[0:dem.shape[0], 0:dem.shape[1]]
    east, north = w + cols + 0.5, s + rows + 0.5
    basin = np.zeros_like(dem)
    for be, bn, depth, reach in lake["basins"]:
        d = np.hypot(east - be, north - bn)
        basin = np.maximum(basin, depth * (0.62 + 0.38 * np.exp(-(d / reach) ** 2)))
    islands = ndimage.binary_fill_holes(water) & ~water
    near_island = ndimage.distance_transform_edt(~islands) if islands.any() else np.full(dem.shape, 1e6)
    ridge = 1 - 0.55 * np.exp(-near_island / lake["island_ridge"])
    # the distance from the shore smoothed first (the raw distance field draws rays from every bend of the shore)
    reach_in = ndimage.gaussian_filter(inside.astype(np.float32), 16.0) * water
    depth = basin * ridge * (1 - np.exp(-reach_in / lake["slope"]))
    depth = ndimage.gaussian_filter(depth, 4.0) * water
    # the deepest cell reaches the lake's known greatest depth (the shape above sets only where it lies)
    depth *= max(b[2] for b in lake["basins"]) / max(float(depth[water].max()), 1e-3)
    height = np.where(water, -np.maximum(depth, 0.05), np.maximum(dem - level, 0.0)).astype(np.float32)

    # ---- habitats
    trees = ndimage.gaussian_filter((cover == 10).astype(np.float32), 6)
    wet = ndimage.gaussian_filter(((cover == 90) | ((cover == 30) & (outside < 25) & ~water)).astype(np.float32), 5)
    sand = np.clip(1 - outside / 7.0, 0, 1) * 0.45 * (1 - trees) * (~water)
    forest = smooth_step(0.25, 0.75, trees) * (~water)

    # ---- the angler's start: a gentle bank with the water to the south (-Z) and depth a few metres out
    best = None
    for c in range(60, dem.shape[1] - 60, 2):
        wet_rows = np.flatnonzero(water[:, c])
        if not len(wet_rows):
            continue
        for r in wet_rows:
            if r + 12 >= dem.shape[0] or r < 40 or water[r + 1, c]:
                continue   # the northern edge of the water in this column
            if height[r + 8, c] < 0.2 or height[r + 8, c] > 2.5 or height[r - 14, c] > -1.2 or height[r - 5, c + 3] > -0.5:
                continue
            if forest[r + 6, c] > 0.6:
                continue
            score = abs(height[r + 4, c] - 0.7) + 0.004 * abs(c - dem.shape[1] / 2) + 0.002 * abs(r - dem.shape[0] / 2)
            if best is None or score < best[0]:
                best = (score, r, c)
    if best is None:
        raise SystemExit("no place for the pier")
    _, pr, pc = best
    step = int(lake.get("step", 1))
    pr, pc = int(pr) - int(pr) % step, int(pc) - int(pc) % step   # the pier on a node of the game's grid
    pe, pn = int(w + pc), int(s + pr)

    # ---- write the game's raster (grid = the cut, origin at the pier)
    out = ROOT / "unity" / "Assets" / "StreamingAssets" / "Terrain" / a.fishery / "surface.ffh"
    out.parent.mkdir(parents=True, exist_ok=True)
    habit = np.stack([forest, sand, wet], -1)
    # every step-th metre (the 1 m work is smoothed enough: the nodes are read as they are)
    hs, ss, hb = height[::step, ::step], shore[::step, ::step], habit[::step, ::step]
    # written beside and swapped in (a scanner holding the old file made a direct open fail with EINVAL)
    tmp = out.with_suffix(".ffh.new")
    with tmp.open("wb") as f:
        f.write(struct.pack("<4siiiii", b"FFH2", -pc, -pr, step, hs.shape[1], hs.shape[0]))
        f.write(np.ascontiguousarray(hs).astype("<f4").tobytes())
        f.write(np.ascontiguousarray(ss).astype("<f4").tobytes())
        f.write(np.clip(np.round(hb * 255), 0, 255).astype(np.uint8).tobytes())
    import os, time
    for attempt in range(20):
        try:
            os.replace(tmp, out)
            break
        except OSError:
            time.sleep(0.5)

    def game(pe_, pn_):
        return (int(round(pe_ - pe)), int(round(pn_ - pn)))

    deepest = np.unravel_index(np.argmin(height), height.shape)
    report = {
        "fishery": a.fishery, "size_m": [dem.shape[1], dem.shape[0]], "step_m": step, "raster": [hs.shape[1], hs.shape[0]], "water_level_m": round(level, 2),
        "pier_epsg": [pe, pn], "max_depth_m": round(float(-height.min()), 2),
        "deepest_game": [int(deepest[1] - pc), int(deepest[0] - pr)],
        "places_game": {k: game(*v) for k, v in lake["places"].items()},
        "water_cells": int(water.sum()),
        # the water's extent in game metres (LocationData.OutlineCz/Rx/Rz: the other anglers search round it)
        "water_game": [int(np.flatnonzero(water.any(0)).min() - pc), int(np.flatnonzero(water.any(1)).min() - pr),
                       int(np.flatnonzero(water.any(0)).max() - pc), int(np.flatnonzero(water.any(1)).max() - pr)],
    }
    print(json.dumps(report, ensure_ascii=False))
    (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    write_tif(work / "height_game.tif", height, bounds, epsg)
    write_tif(work / "shore.tif", shore, bounds, epsg)

    # ---- the sources
    doc = ROOT / "docs" / "terrain" / f"{a.fishery}.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# {a.fishery}: teren 1:1", "",
             f"Pierwowzór: {lake['name']}. Wycinek {dem.shape[1]} × {dem.shape[0]} m (EPSG:{epsg}, W {w}, S {s}, E {e}, N {n}),"
             f" 1 m = 1 jednostka gry (siatka gry co {step} m), poziom wody {level:.2f} m n.p.m. = 0. Pomost gracza w EPSG:{epsg} ({pe}, {pn}).", "",
             "## Co jest zmierzone, a co szacowane", "",
             f"- Ląd: zmierzony: {lidar_share * 100:.0f} % wycinka z LiDAR 1 m"
             + ("" if lidar_share >= 0.999 else ", reszta (skraje bez kafli LiDAR) z Copernicus DEM 30 m, wygładzona i dopasowana wysokością") + ".",
             "- Linia brzegu: z poziomu wody w modelu terenu w obrębie wody z WorldCover.",
             f"- Dno: **szacowane** (brak otwartych danych sonarowych). Głębokość maksymalna każdej misy z ogólnie znanych"
             f" danych ({', '.join(f'{d:.1f} m' for *_, d, _ in [(b[0], b[1], b[2], b[3]) for b in lake['basins']])}), stromy stok"
             f" przybrzeżny (2/3 głębokości po ok. {lake['slope']:.0f} m od brzegu), płycizny wokół wysp. Model: {report['max_depth_m']} m.",
             "- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.", "",
             "## Źródła", ""]
    lines += [f"- {t}: {u} ({lic})" for t, u, lic in lake["sources"]]
    lines += ["", "Oznaczenie wymagane przez CC BY 4.0: dane zostały przycięte, przeskalowane do siatki 1 m i połączone z szacowanym dnem.", ""]
    doc.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", out, doc)


if __name__ == "__main__":
    main()

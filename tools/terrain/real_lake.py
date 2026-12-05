"""The fisheries' terrain 1:1 from real geodata (the standard of docs/FISHFOLD_PLAN_TOPOGRAFII.md, after Codex's
Walden Pond prototype): run with QGIS's Python (GDAL, numpy, scipy):

    "C:\\Program Files\\QGIS 4.2.3\\bin\\o4w_env.bat" && python tools/terrain/real_lake.py <fishery|all> [--work DIR]

For each fishery in LAKES (its real model in the "Pierwowzory krajobrazów" table of docs/ROZWOJ.md):
- the land: the national LiDAR where it is open and reachable (Slovenia's ARSO 1 m), else Copernicus DEM GLO-30 (a
  surface model: smoothed, the banks eased down to the water), cut to the chosen rectangle (the playable area plus
  Lake's 35 m forest margin);
- the water: ESA WorldCover 2021's water (10 m) - with LiDAR also the model's flat water at its level -, the largest
  piece, islands kept; its level = 0;
- the bottom: estimated where no open sonar survey exists (docs/terrain/<id>.md says so): the known depth reached away
  from the shore through the lake's littoral slope, shallower round islands;
- habitats (FFH2: forest, sand, wet) from WorldCover (trees, wetland, grass by the water) and the shore;
- the start: the angler's pier at the game's origin on a shore with the water to -Z, the north up (+Z);
- the fishery's own sights (its Landmarks' kinds) put where the real shore suits them: rock islets off the shore, fishing
  platforms and a stilt house in the shallows, a footbridge over the narrowest channel, a dike across the lake's end;
  named places (Bled's island and castle) where they really are;
writes unity/Assets/StreamingAssets/Terrain/<id>/surface.ffh, the fishery's data/locations/<id>.tres (outline, deepest
spot, landmarks, rock line = the real tree line over the water), build/terrain/<id>/ (GeoTIFFs for QGIS, report) and
docs/terrain/<id>.md (sources, licences, what is measured and what is estimated). Then tools/unity/tres_to_json.py.
"""
import argparse
import json
import math
import os
import re
import struct
import time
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

WORLDCOVER = ("Pokrycie terenu: ESA WorldCover 10 m 2021 v200 (© ESA WorldCover project 2021, dane Copernicus Sentinel)",
              "https://esa-worldcover.org", "CC BY 4.0")
COPERNICUS = ("Model terenu: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 i © Airbus Defence and Space GmbH 2014-2018,"
              " w ramach programu Copernicus UE i ESA", "https://spacedata.copernicus.eu/collections/copernicus-digital-elevation-model",
              "licencja Copernicus DEM (wolne użycie, także komercyjne, z podaniem źródła)")


def lake(name, centre, size, depth, slope, treeline, epsg, why, snowline=None, bank=0.45, dem="copernicus", **extra):
    return dict(name=name, centre=centre, size=size, depth=depth, slope=slope, treeline=treeline, epsg=epsg, why=why,
                snowline=snowline, bank=bank, dem=dem, step=2, **extra)


LAKES = {
    # Bellcliff Lake <- Lake Bled (Slovenia): the island with its church, the castle on its cliff, the whole lake.
    "jezioro": dict(
        name="Lake Bled (Blejsko jezero), Slovenija",
        epsg=3794, bounds=(428850, 135750, 431450, 137200), step=2, dem="arso",
        basins=[(429520, 136250, 30.6, 260.0), (430560, 136420, 25.0, 300.0)],
        slope=38.0, island_ridge=140.0, treeline=1700, snowline=None, bank=None,
        places={"island": (429985, 136235), "castle": (430779, 137060)},
        landmarks=["chapel@island,180,1", "tower@castle,200"],
        why="Głębokość maksymalna 30,6 m (zachodnia misa), dwie misy rozdzielone grzbietem pod wyspą.",
        depth_source=("Lake Bled: głębokość i misy", "https://en.wikipedia.org/wiki/Lake_Bled"),
    ),
    # Twinbasin Reach <- Windermere at Belle Isle: the lake narrows round the island group between its two basins.
    "staw": lake("Windermere przy Belle Isle, Kumbria, Anglia", (54.3615, -2.9330), (1700, 2400), 30.0, 70.0, 450, 27700,
                 "Basen północny do 64 m, południowy do 42 m; przy Belle Isle płytkie przewężenie z wyspami. W wycinku do 30 m.",
                 bank=0.35, depth_source=("Windermere: baseny i głębokości", "https://en.wikipedia.org/wiki/Windermere")),
    # Reedmantle Bay <- Balaton's sheltered reed bay beside the Tihany peninsula.
    "zatoka": lake("Balaton, zatoka przy półwyspie Tihany, Węgry", (46.9120, 17.9000), (2400, 1700), 3.6, 140.0, 800, 23700,
                   "Balaton jest płytki (średnio 3,2 m); zatoki przy Tihany do ok. 3,5 m, łagodne dno.",
                   bank=0.25, depth_source=("Balaton: głębokość", "https://en.wikipedia.org/wiki/Lake_Balaton")),
    # Beechfold Lake <- Lake Rotoiti (Nelson Lakes, New Zealand): Kerr Bay and the steep wooded trough to the south.
    "gory": lake("Lake Rotoiti, Kerr Bay i West Bay, Nelson Lakes, Nowa Zelandia", (-41.8150, 172.8380), (1700, 2400), 60.0, 55.0, 1400, 2193,
                 "Rynna polodowcowa do 82 m; w północnej części wycinka do ok. 60 m, strome stoki.",
                 bank=0.6, depth_source=("Lake Rotoiti (Nelson Lakes): głębokość", "https://en.wikipedia.org/wiki/Lake_Rotoiti_(Tasman)")),
    # Willowdrum Isles <- Upper Lough Erne: drowned drumlins, islands and channels among the wetlands.
    "starorzecze": lake("Upper Lough Erne, wyspy przy zamku Crom, Irlandia Północna", (54.1700, -7.4500), (2400, 1700), 6.0, 45.0, 500, 2157,
                        "Upper Lough Erne jest płytkie (średnio ok. 2,3 m); kanały między wyspami do kilku metrów.",
                        bank=0.25, depth_source=("Upper Lough Erne: głębokość", "https://en.wikipedia.org/wiki/Lough_Erne")),
    # Lowbank Narrows <- Loch Lomond at Rowardennan: the wide southern loch turns into the narrow, deep northern one.
    "jezioro_brzosz": lake("Loch Lomond przy Rowardennan, Szkocja", (56.1350, -4.6480), (1700, 2400), 70.0, 60.0, 400, 27700,
                           "Południowa część płytka (do ok. 20 m), północna wąska i głęboka (do 190 m); w wycinku do 70 m.",
                           bank=0.5, depth_source=("Loch Lomond: głębokość", "https://en.wikipedia.org/wiki/Loch_Lomond")),
    # Limestone Gate <- Lake Garda at Punta San Vigilio: steep shores over the narrowing between the basins.
    "wyrobisko": lake("Jezioro Garda przy Punta San Vigilio, Włochy", (45.5800, 10.6950), (2400, 1700), 90.0, 70.0, 1500, 32632,
                      "Garda ma do 346 m; przy wschodnim brzegu koło San Vigilio do ok. 90 m w wycinku, szybki spadek za żwirem.",
                      bank=0.6, depth_source=("Lake Garda: głębokość", "https://en.wikipedia.org/wiki/Lake_Garda")),
    # Longpine Skerries <- Lake Inari: winding straits and rocky pine islands.
    "pojezierze": lake("Jezioro Inari, szkiery koło Ukonsaari, Finlandia", (68.9500, 27.2000), (2400, 1700), 35.0, 50.0, 330, 3067,
                       "Inari ma do 92 m; między wyspami w wycinku do ok. 35 m.",
                       bank=0.35, depth_source=("Lake Inari: głębokość", "https://en.wikipedia.org/wiki/Lake_Inari")),
    # Caldera Arms <- Yellowstone Lake's West Thumb: the caldera bay and its forested shores.
    "rozlewisko": lake("Yellowstone Lake, West Thumb, Wyoming, USA", (44.4050, -110.5600), (2400, 1700), 50.0, 70.0, 3000, 26912,
                       "West Thumb to kaldera do ok. 53 m; w wycinku do 50 m.",
                       bank=0.35, snowline=3300, depth_source=("Yellowstone Lake, West Thumb", "https://www.nps.gov/yell/learn/nature/yellowstone-lake.htm")),
    # Gravelbend Reservoir <- Lake Minnewanka (Banff): the reservoir's dammed western end under the mountains.
    "zapora": lake("Lake Minnewanka, zachodni kraniec z zaporą, Banff, Kanada", (51.2480, -115.4950), (2400, 1700), 60.0, 60.0, 2300, 26911,
                   "Zbiornik do 142 m; przy zachodnim krańcu w wycinku do ok. 60 m.",
                   bank=0.55, snowline=2600, depth_source=("Lake Minnewanka: głębokość", "https://en.wikipedia.org/wiki/Lake_Minnewanka")),
}


# each fishery's own sights (as the hand-made maps had them)
KINDS = {
    "gory": ["rocks", "rocks"], "jezioro_brzosz": ["rocks", "platforms"], "pojezierze": ["rocks", "rocks", "rocks"],
    "rozlewisko": ["rocks", "platforms"], "starorzecze": ["stilthouse", "bridge"], "staw": ["platforms", "rocks"],
    "wyrobisko": ["rocks", "rocks", "platforms"], "zapora": ["dike", "rocks", "rocks"], "zatoka": ["platforms", "stilthouse"],
}


def fetch(url, path):
    if path.exists() and path.stat().st_size > 0:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        path.write_bytes(r.read())
    return path


def transformer(a, b):
    s, t = osr.SpatialReference(), osr.SpatialReference()
    s.ImportFromEPSG(a)
    t.ImportFromEPSG(b)
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    t.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return osr.CoordinateTransformation(s, t)


def arso_tiles(bounds, work):
    """ARSO's 1 km DMR tiles (TM1_<E km>_<N km>.asc, block b_36 round Bled; other blocks are found by trying)."""
    w, s, e, n = bounds
    files = []
    for ek in range(int(w // 1000), int(math.ceil(e / 1000))):
        for nk in range(int(s // 1000), int(math.ceil(n / 1000))):
            name = f"TM1_{ek}_{nk}.asc"
            path = work / "dem" / name
            if not path.exists():
                for block in [36, 35, 37]:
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


def lonlat_box(bounds, epsg):
    w, s, e, n = bounds
    t = transformer(epsg, 4326)
    lons, lats = zip(*[t.TransformPoint(x, y)[:2] for x in (w, e) for y in (s, n)])
    return min(lons), min(lats), max(lons), max(lats)


def copernicus(bounds, epsg, work):
    """Copernicus DEM GLO-30 (AWS open data) over the cut, at 1 m (bilinear), NaN where it has nothing."""
    lo0, la0, lo1, la1 = lonlat_box(bounds, epsg)
    urls = []
    for lat in range(int(math.floor(la0)), int(math.floor(la1)) + 1):
        for lon in range(int(math.floor(lo0)), int(math.floor(lo1)) + 1):
            name = f"Copernicus_DSM_COG_10_{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00_DEM"
            urls.append(f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif")
    vrt = gdal.BuildVRT(str(work / "cop.vrt"), urls)
    vrt = None
    a = warp(str(work / "cop.vrt"), bounds, epsg, work, "copernicus_1m.tif", nodata=-9999)
    a[a < -100] = np.nan
    print(f"copernicus: {len(urls)} tile(s), {np.isnan(a).mean() * 100:.1f} % without data")
    return a


def worldcover(bounds, epsg, work):
    """ESA WorldCover 2021 (10 m classes), read windowed from its cloud-optimised 3x3 degree tiles."""
    lo0, la0, lo1, la1 = lonlat_box(bounds, epsg)
    urls = []
    for lat in range(int(math.floor(la0 / 3)) * 3, int(math.floor(la1 / 3)) * 3 + 1, 3):
        for lon in range(int(math.floor(lo0 / 3)) * 3, int(math.floor(lo1 / 3)) * 3 + 1, 3):
            tile = f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}"
            urls.append(f"/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif")
    gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
    vrt = gdal.BuildVRT(str(work / "wc.vrt"), urls)
    vrt = None
    return warp(str(work / "wc.vrt"), bounds, epsg, work, "worldcover_1m.tif", resample="near")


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


def fill_nan(a):
    holes = ~np.isfinite(a)
    if holes.any():
        a = a[tuple(ndimage.distance_transform_edt(holes, return_distances=False, return_indices=True))]
    return a


def largest(mask):
    labels, count = ndimage.label(mask)
    if count == 0:
        return mask
    sizes = ndimage.sum(mask, labels, range(1, count + 1))
    return labels == (1 + int(np.argmax(sizes)))


def fill_small_holes(water, area):
    holes = ndimage.binary_fill_holes(water) & ~water
    labels, count = ndimage.label(holes)
    if count:
        sizes = ndimage.sum(holes, labels, range(1, count + 1))
        small = np.isin(labels, 1 + np.flatnonzero(sizes < area))
        water = water | small
    return water


def place_landmarks(kinds, height, water, inside, pr, pc, step):
    """Each kind where the real shore suits it, in game metres from the pier (the order of the fishery's list)."""
    rows, cols = np.mgrid[0:height.shape[0], 0:height.shape[1]]
    dist = np.hypot(rows - pr, cols - pc)
    depth = np.where(water, -height, 0)
    used = []
    out = []

    def pick(mask, near, far, prefer=None):
        m = mask & (dist >= near) & (dist <= far)
        for r0, c0 in used:
            m &= np.hypot(rows - r0, cols - c0) > 45
        idx = np.flatnonzero(m[::3, ::3])
        if not len(idx):
            return None
        rr, cc = np.unravel_index(idx, m[::3, ::3].shape)
        rr, cc = rr * 3, cc * 3
        score = dist[rr, cc] if prefer is None else prefer[rr, cc]
        k = int(np.argmin(score))
        used.append((rr[k], cc[k]))
        return rr[k], cc[k]

    ridge = (inside == ndimage.maximum_filter(inside, size=17)) & water
    gy, gx = np.gradient(ndimage.gaussian_filter(inside.astype(np.float32), 3))
    for kind in kinds:
        spot = None
        extra = ""
        if kind == "rocks":
            spot = pick(water & (inside >= 3) & (inside <= 9), 70, 330)
        elif kind == "platforms":
            spot = pick(water & (depth >= 0.6) & (depth <= 2.5) & (inside <= 25), 20, 220)
        elif kind == "stilthouse":
            spot = pick(water & (depth >= 0.5) & (depth <= 1.6) & (inside <= 30), 40, 260)
        elif kind in ("bridge", "dike"):
            lo, hi = (5, 14) if kind == "bridge" else (10, 45)
            far = 320 if kind == "bridge" else 900
            spot = pick(ridge & (inside >= lo) & (inside <= hi), 40, far,
                        prefer=None if kind == "bridge" else -dist)
            if spot:
                r, c = spot
                # across the channel: along the slope of the distance from the land
                ax, az = gx[r, c], gy[r, c]
                if abs(ax) + abs(az) < 1e-6:
                    ax, az = 1.0, 0.0
                ax, az = -az, ax      # the gradient runs along the channel's axis at its middle: turn it across
                yaw = math.degrees(math.atan2(-az, ax))
                extra = f",{yaw:.0f},{2 * inside[r, c] + 8:.0f}"
        if spot is None and kind == "dike":
            # the lake's end where no narrow crossing was found: the westernmost water by the shore, across north-south
            m = water & (inside >= 6) & (inside <= 20) & (dist < 900)
            if m.any():
                rr, cc = np.nonzero(m)
                k = int(np.argmin(cc))
                spot, extra = (rr[k], cc[k]), ",90,60"
                used.append(spot)
        if spot is None:
            print(f"landmark {kind}: no place on this shore, left out")
            continue
        r, c = spot
        x, z = int(c - pc), int(r - pr)
        out.append(f"{kind},{x},{z}{extra}")
    return out


def grade_bellcliff_access(height, shore, habitat, x_min, z_min, step):
    """Gravel entry beside the pier. Keep the raster's shoreline and the unmodified slopes beyond the entry."""
    xs = x_min + np.arange(height.shape[1]) * step
    zs = z_min + np.arange(height.shape[0]) * step
    cols = np.flatnonzero(np.abs(xs - 10) < 8)
    rows = np.flatnonzero(np.abs(zs - 7) < 9)
    patch = np.ix_(rows, cols)

    def fade(delta, inner, outer):
        t = np.clip((delta - inner) / (outer - inner), 0.0, 1.0)
        return 1.0 - t * t * (3.0 - 2.0 * t)

    across = fade(np.abs(xs[cols] - 10), 2, 8)
    length = fade(np.abs(zs[rows] - 7), 3, 9)
    weight = length[:, None] * across[None, :]
    signed_shore = shore[patch]
    original = height[patch]
    target = np.sign(original) * np.abs(signed_shore) * 0.20
    height[patch] = original + (target - original) * weight
    habitat[patch + (0,)] *= 1.0 - weight
    habitat[patch + (1,)] = np.maximum(habitat[patch + (1,)], weight)
    habitat[patch + (2,)] *= 1.0 - weight


def update_tres(fid, values):
    path = ROOT / "data" / "locations" / f"{fid}.tres"
    text = path.read_text(encoding="utf-8")
    for key, value in values.items():
        line = f"{key} = {value}"
        text, n = re.subn(rf"(?m)^{re.escape(key)} = .*$", line, text)
        if n == 0:
            text = text.rstrip("\n") + "\n" + line + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def build(fid):
    cfg = LAKES[fid]
    work = ROOT / "build" / "terrain" / fid
    work.mkdir(parents=True, exist_ok=True)
    epsg = cfg["epsg"]
    if "bounds" in cfg:
        bounds = cfg["bounds"]
    else:
        lat, lon = cfg["centre"]
        ce, cn = transformer(4326, epsg).TransformPoint(lon, lat)[:2]
        sw, sh = cfg["size"]
        bounds = (round(ce - sw / 2), round(cn - sh / 2), round(ce + sw / 2), round(cn + sh / 2))
    w, s, e, n = bounds
    step = int(cfg.get("step", 1))

    # ---- the land
    lidar_share = 0.0
    if cfg["dem"] == "arso":
        tiles = arso_tiles(bounds, work)
        vrt = gdal.BuildVRT(str(work / "dem.vrt"), tiles, srcNodata=-9999, VRTNodata=-9999)
        vrt = None
        dem = warp(str(work / "dem.vrt"), bounds, epsg, work, "dem_1m.tif", srs=f"EPSG:{epsg}", nodata=-9999)
        dem[dem < -100] = np.nan
        lidar_share = float(np.isfinite(dem).mean())
    else:
        dem = np.full((n - s, e - w), np.nan, np.float32)
    if lidar_share < 1.0:
        cop = ndimage.gaussian_filter(fill_nan(copernicus(bounds, epsg, work)), 14.0)
        if lidar_share > 0:
            both = np.isfinite(dem)
            cop += float(np.median(dem[both] - cop[both]))
            gap = ~np.isfinite(dem)
            near, idx = ndimage.distance_transform_edt(gap, return_indices=True)
            t = np.clip(near / 40.0, 0, 1)
            dem = np.where(gap, dem[tuple(idx)] * (1 - t) + cop * t, dem)
        else:
            dem = cop
    dem = fill_nan(dem)

    # ---- land cover and the water
    cover = worldcover(bounds, epsg, work)
    wc = cover == 80
    if lidar_share > 0.5:
        level = float(np.median(dem[ndimage.binary_erosion(wc, iterations=12)]))
        water = (dem <= level + 0.25) & ndimage.binary_dilation(wc, iterations=8)
        water = ndimage.binary_opening(water, iterations=2)
    else:
        # the 10 m classes, their stair-steps smoothed into a natural shore
        water = ndimage.gaussian_filter(wc.astype(np.float32), 4.0) > 0.5
        level = float(np.median(dem[ndimage.binary_erosion(wc, iterations=20)]))
    water = fill_small_holes(largest(water), 600)
    inside = ndimage.distance_transform_edt(water)
    outside = ndimage.distance_transform_edt(~water)
    shore = (inside - outside).astype(np.float32)
    shore -= np.sign(shore) * 0.5

    # ---- the bottom (estimated)
    reach_in = ndimage.gaussian_filter(inside.astype(np.float32), 16.0) * water
    islands = ndimage.binary_fill_holes(water) & ~water
    near_island = ndimage.distance_transform_edt(~islands) if islands.any() else np.full(dem.shape, 1e6)
    ridge = 1 - 0.55 * np.exp(-near_island / cfg.get("island_ridge", 90.0))
    if "basins" in cfg:
        rows, cols = np.mgrid[0:dem.shape[0], 0:dem.shape[1]]
        east, north = w + cols + 0.5, s + rows + 0.5
        basin = np.zeros_like(dem)
        for be, bn, d, reach in cfg["basins"]:
            basin = np.maximum(basin, d * (0.62 + 0.38 * np.exp(-(np.hypot(east - be, north - bn) / reach) ** 2)))
        target = max(b[2] for b in cfg["basins"])
    else:
        basin = np.full(dem.shape, cfg["depth"], np.float32)
        target = cfg["depth"]
    depth = basin * ridge * (1 - np.exp(-reach_in / cfg["slope"]))
    depth = ndimage.gaussian_filter(depth, 4.0) * water
    depth *= target / max(float(depth[water].max()), 1e-3)
    land = np.maximum(dem - level, 0.0)
    if cfg.get("bank"):
        # a surface model's tree tops and 30 m cells stand as a wall at the water: the banks rise at the lake's own slope
        # (the cap smoothed: a raw distance field leaves ridged cones running down to every bend of the shore)
        land = np.minimum(land, ndimage.gaussian_filter((0.12 + outside * cfg["bank"]).astype(np.float32), 6.0))
    height = np.where(water, -np.maximum(depth, 0.05), land).astype(np.float32)

    # ---- habitats
    trees = ndimage.gaussian_filter((cover == 10).astype(np.float32), 6)
    wet = ndimage.gaussian_filter(((cover == 90) | ((cover == 30) & (outside < 25) & ~water)).astype(np.float32), 5)
    sand = np.clip(1 - outside / 7.0, 0, 1) * 0.45 * (1 - trees) * (~water)
    forest = smooth_step(0.25, 0.75, trees) * (~water)

    # ---- the angler's start: a gentle bank with the water to the south (-Z) and depth a few metres out
    # the water a cast's length out deep enough to fish (shallow lakes like Balaton: a little further out)
    need, probe, close = (1.2, 14, 0.48) if target > 8 else (0.2 * target, 50, 0.05)

    def search(height, water, forest):
        best = None
        for c in range(80, height.shape[1] - 80, 2):
            for r in np.flatnonzero(water[:, c]):
                if r + 12 >= height.shape[0] or r < 60 or water[r + 1, c]:
                    continue
                if height[r + 8, c] < 0.15 or height[r + 8, c] > 2.5 or height[r - probe, c] > -need or height[r - 5, c + 3] > -close:
                    continue
                if forest[r + 6, c] > 0.6 or not water[r - 40, c]:
                    continue
                score = abs(height[r + 4, c] - 0.7) + 0.004 * abs(c - height.shape[1] / 2) + 0.004 * abs(r - height.shape[0] / 2)
                if best is None or score < best[0]:
                    best = (score, r, c)
        return best

    # the pier faces -Z: where no shore of this cut has its water to the south, the whole cut is turned by quarters
    # (the map's north then points elsewhere: docs/terrain/<id>.md says where)
    turn, best = 0, None
    for k in range(4):
        found = search(np.rot90(height, k), np.rot90(water, k), np.rot90(forest, k))
        if found is not None and (best is None or k == 0):
            turn, best = k, found
            if k == 0:
                break
    if best is None:
        raise SystemExit(f"{fid}: no place for the pier")
    if turn:
        H0, W0 = height.shape
        index = np.rot90(np.arange(H0 * W0).reshape(H0, W0), turn)
        height, water, forest = np.rot90(height, turn).copy(), np.rot90(water, turn).copy(), np.rot90(forest, turn).copy()
        shore, inside = np.rot90(shore, turn).copy(), np.rot90(inside, turn).copy()
        sand, wet = np.rot90(sand, turn).copy(), np.rot90(wet, turn).copy()
    _, pr, pc = best
    pr, pc = int(pr) - int(pr) % step, int(pc) - int(pc) % step
    # a navigable approach to the pier on every lake (Codex's maps kept one too): the boat moored beside it needs
    # 0.55 m, the float 13 m out 1 m; on shallow Balaton the bank alone gives 0.3 m there
    dig = np.zeros(height.shape, np.float32)
    r0 = max(pr - 50, 0)
    for r in range(r0, pr):
        dig[r, max(pc - 22, 0):pc + 23] = min(0.75 + (pr - r) * 0.09, 1.8)
    dig = ndimage.gaussian_filter(dig, 4.0)
    height = np.where(water & (dig > 0.05), np.minimum(height, -dig), height).astype(np.float32)
    if turn:
        o = int(index[pr, pc])
        pe, pn = int(w + o % W0), int(s + o // W0)
    else:
        pe, pn = int(w + pc), int(s + pr)
    north = ["+Z (w górę mapy)", "+X (w prawo)", "-Z (w dół)", "-X (w lewo)"][turn]

    # ---- the game's raster
    out = ROOT / "unity" / "Assets" / "StreamingAssets" / "Terrain" / fid / "surface.ffh"
    out.parent.mkdir(parents=True, exist_ok=True)
    habit = np.stack([forest, sand, wet], -1)
    if fid == "jezioro":
        grade_bellcliff_access(height, shore, habit, -pc, -pr, 1)
    hs, ss, hb = height[::step, ::step], shore[::step, ::step], habit[::step, ::step]
    tmp = out.with_suffix(".ffh.new")
    with tmp.open("wb") as f:
        f.write(struct.pack("<4siiiii", b"FFH2", -pc, -pr, step, hs.shape[1], hs.shape[0]))
        f.write(np.ascontiguousarray(hs).astype("<f4").tobytes())
        f.write(np.ascontiguousarray(ss).astype("<f4").tobytes())
        f.write(np.clip(np.round(hb * 255), 0, 255).astype(np.uint8).tobytes())
    for _ in range(20):   # a scanner holding the old file made a direct open fail with EINVAL
        try:
            os.replace(tmp, out)
            break
        except OSError:
            time.sleep(0.5)

    # ---- the fishery's data: outline, deepest spot within reach, sights, rock line
    rows, cols = np.mgrid[0:height.shape[0], 0:height.shape[1]]
    reach = water & (np.hypot(rows - pr, cols - pc) < 450)
    hole = np.unravel_index(np.argmin(np.where(reach, height, 0)), height.shape)
    xs, zs = np.flatnonzero(water.any(0)) - pc, np.flatnonzero(water.any(1)) - pr
    tres = ROOT / "data" / "locations" / f"{fid}.tres"
    old = re.search(r"(?m)^Landmarks = PackedStringArray\((.*)\)$", tres.read_text(encoding="utf-8"))
    kinds = KINDS.get(fid) or ([k.strip().strip('"').split(",")[0] for k in old.group(1).split('",')] if old and old.group(1).strip() else [])
    if "landmarks" in cfg:
        marks = []
        for item in cfg["landmarks"]:
            kind, rest = item.split("@")
            place, args = rest.split(",", 1)
            pe_, pn_ = cfg["places"][place]
            marks.append(f"{kind},{int(round(pe_ - pe))},{int(round(pn_ - pn))},{args}")
    else:
        marks = place_landmarks(kinds, height, water, inside, pr, pc, step)
    values = {
        "OutlineCz": str(int((zs.min() + zs.max()) / 2)),
        "OutlineRx": str(int((xs.max() - xs.min()) / 2)),
        "OutlineRz": str(int((zs.max() - zs.min()) / 2)),
        "HolePos": f"Vector2({float(hole[1] - pc):.1f}, {float(hole[0] - pr):.1f})",
        "Landmarks": "PackedStringArray(" + ", ".join(f'"{m}"' for m in marks) + ")",
        "RockLine": f"{cfg['treeline'] - level:.1f}",
        "SnowLine": f"{(cfg['snowline'] - level):.1f}" if cfg.get("snowline") else "999",
    }
    update_tres(fid, values)

    report = {
        "fishery": fid, "bounds": bounds, "epsg": epsg, "size_m": [height.shape[1], height.shape[0]], "step_m": step, "turn_deg": 90 * turn,
        "raster": [hs.shape[1], hs.shape[0]], "water_level_m": round(level, 2), "lidar_share": round(lidar_share, 3),
        "pier_epsg": [pe, pn], "max_depth_m": round(float(-height.min()), 2), "water_cells": int(water.sum()),
        "highest_m": round(float(height.max()), 1), **values,
    }
    print(json.dumps(report, ensure_ascii=False))
    (work / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    write_tif(work / "height_game.tif", np.rot90(height, -turn) if turn else height, bounds, epsg)

    # ---- the sources
    doc = ROOT / "docs" / "terrain" / f"{fid}.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    land_line = (f"- Ląd: zmierzony: {lidar_share * 100:.0f} % wycinka z LiDAR 1 m"
                 + ("" if lidar_share >= 0.999 else ", reszta z Copernicus DEM 30 m (model powierzchni: wygładzony, dopasowany wysokością)") + "."
                 if lidar_share > 0 else
                 f"- Ląd: Copernicus DEM 30 m (model powierzchni z koronami drzew): wygładzony, brzegi łagodzone do spadku {cfg['bank']:.2f} m/m przy wodzie.")
    src = [COPERNICUS, WORLDCOVER]
    if cfg["dem"] == "arso":
        src.insert(0, ("Model terenu: ARSO, LiDAR DMR 1 m (Agencija RS za okolje)", "https://gis.arso.gov.si/evode/", "CC BY 4.0"))
    t, u = cfg["depth_source"]
    lines = [f"# {fid}: teren 1:1", "",
             f"Pierwowzór: {cfg['name']}. Wycinek {dem.shape[1]} × {dem.shape[0]} m (EPSG:{epsg}, W {w}, S {s}, E {e}, N {n}),"
             f" 1 m = 1 jednostka gry (siatka gry co {step} m), poziom wody {level:.2f} m n.p.m. = 0."
             f" Pomost gracza w EPSG:{epsg} ({pe}, {pn})."
             + (f" Wycinek obrócony o {90 * turn}° (pomost patrzy na wodę), północ w grze: {north}." if turn else ""), "",
             "## Co jest zmierzone, a co szacowane", "",
             land_line,
             "- Linia brzegu: woda z ESA WorldCover 10 m" + (" i płaska woda w modelu LiDAR" if lidar_share > 0.5 else ", wygładzona") + ".",
             f"- Dno: **szacowane** (brak otwartych danych sonarowych). {cfg['why']} Stok przybrzeżny: 2/3 głębokości po ok."
             f" {cfg['slope']:.0f} m od brzegu, płycizny przy wyspach. Najgłębsze miejsce w modelu: {report['max_depth_m']} m.",
             "- Las, mokradła i piasek: z ESA WorldCover 10 m i odległości od brzegu.",
             *([] if fid != "jezioro" else ["- Przy pomoście wprowadzono wąskie żwirowe zejście dla gracza. Zmiana jest lokalna, a główny obrys wody pozostał zgodny z maską akwenu."]),
             f"- Obiekty łowiska (skałki, pomosty, mostek, grobla) ustawione automatycznie tam, gdzie pasuje brzeg: {', '.join(marks) or 'brak'}.",
             "", "## Źródła", ""]
    lines += [f"- {a}: {b} ({c})" for a, b, c in src]
    lines += [f"- {t}: {u} (wiedza ogólna, do oszacowania dna)", "",
              "Zmiany względem danych źródłowych: przycięcie, przeskalowanie do siatki 1 m, wygładzenie, połączenie z szacowanym dnem.", ""]
    doc.write_text("\n".join(lines), encoding="utf-8")
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fishery")
    a = ap.parse_args()
    ids = list(LAKES) if a.fishery == "all" else a.fishery.split(",")
    for fid in ids:
        try:
            build(fid)
        except SystemExit as e:
            print("FAILED", fid, e)


if __name__ == "__main__":
    main()

"""National relief tiles and a land mask, both from GSI elevation tiles (国土地理院 標高タイル, dem_png).

Fetch: hierarchical over Japan, z5 to z11. A tile's four children are fetched only if it has land (any pixel that is not
"no data"; the tiles mark sea as no data, but lakes carry an elevation). ~0.2 s between requests on each of 4 connections. Cached in
data/raw/gsi_dem_png/z{z}/; 404s (all sea) are listed in data/raw/gsi_dem_png/missing.json so reruns skip them.
Relief: one hillshade per zoom (5–11), each computed from that zoom's own DEM with a 3×3 neighbourhood so tile edges
match; brown shade + white highlight, transparent over sea; WebP in a raster PMTiles. The page overzooms z11.
Land mask: z10 land pixels (≈120 m) polygonized, written to data/interim/dem_land.gpkg (EPSG:3857). 20_national_layers.py
uses it to find land that no village covers (city cores, Ezo, Ryukyu) and to draw land at low zoom.
Usage: 21_relief.py <out_relief.pmtiles> [--fetch-only]
"""
import io, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, requests
from PIL import Image
from pathlib import Path

D = "data/raw/gsi_dem_png"
MISS = f"{D}/missing.json"
missing = set(json.load(open(MISS))) if os.path.exists(MISS) else set()
S = requests.Session(); S.headers["User-Agent"] = "tokugawa-map research (personal, non-commercial)"
NA = 2 ** 23

def path(z, x, y): return f"{D}/z{z}/{z}_{x}_{y}.png"
def fetch(z, x, y):
    """Cached tile path, or None for an all-sea (404) tile."""
    f, k = path(z, x, y), f"{z}/{x}/{y}"
    if os.path.exists(f): return f
    if k in missing: return None
    os.makedirs(f"{D}/z{z}", exist_ok=True)
    for i in range(5):
        try:
            r = S.get(f"https://cyberjapandata.gsi.go.jp/xyz/dem_png/{z}/{x}/{y}.png", timeout=30); time.sleep(0.2)
            if r.status_code == 404: missing.add(k); return None
            r.raise_for_status(); Path(f).write_bytes(r.content); return f
        except requests.RequestException as e:
            print("retry", k, e); time.sleep(5 * (i + 1))
    raise SystemExit(f"gave up on {k}")

def dem(z, x, y):
    f = path(z, x, y)
    if not os.path.exists(f): return None
    a = np.asarray(Image.open(f).convert("RGB")).astype(np.int64)
    v = a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]
    return np.where(v == NA, np.nan, np.where(v < NA, v * 0.01, (v - 2 ** 24) * 0.01)).astype("float32")

def has_land(z, x, y):
    a = dem(z, x, y); return a is not None and not np.isnan(a).all()

# ---- fetch -------------------------------------------------------------------------------------------------------------
def tx(lon, z): return int((lon + 180) / 360 * 2 ** z)
def ty(lat, z): return int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2 ** z)
Z0, Z1 = 5, 11
level = [(x, y) for x in range(tx(122.5, Z0), tx(146.5, Z0) + 1) for y in range(ty(46.0, Z0), ty(23.5, Z0) + 1)]
tiles = {}
for z in range(Z0, Z1 + 1):
    with ThreadPoolExecutor(4) as ex:                                 # 4 connections, each ≥0.2 s apart: ≤ ~4 req/s
        got = [xy for xy, f in zip(level, ex.map(lambda t: fetch(z, *t), level)) if f]
    land = [(x, y) for x, y in got if has_land(z, x, y)]
    tiles[z] = land
    Path(MISS).write_text(json.dumps(sorted(missing)), encoding="utf-8")
    print(f"z{z}: requested {len(level)}, tiles {len(got)}, with land {len(land)}", flush=True)
    level = [(2 * x + i, 2 * y + j) for x, y in land for i in (0, 1) for j in (0, 1)]
if "--fetch-only" in sys.argv: sys.exit()

# ---- hillshade pyramid ---------------------------------------------------------------------------------------------------
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer
SHADE = np.array([61, 47, 34])
def exaggeration(z): return 1.8 * 1.35 ** (11 - z)          # low zooms flatten relief; scale it back up
def hillshade(z, x, y):
    blk = np.full((768, 768), np.nan, "float32")
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            a = dem(z, x + i, y + j)
            if a is not None: blk[(j + 1) * 256:(j + 2) * 256, (i + 1) * 256:(i + 2) * 256] = a
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + .5) / 2 ** z))))
    res = 40075016.686 / (256 * 2 ** z) * math.cos(math.radians(lat))
    zz = np.nan_to_num(blk, nan=0.0) * exaggeration(z)
    gy, gx = np.gradient(zz, res); slope = np.arctan(np.hypot(gx, gy)); aspect = np.arctan2(-gx, gy)
    az, alt = np.radians(315), np.radians(42); flat = np.sin(alt)
    hs = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect), 0, 1)[256:512, 256:512]
    dark = np.clip((flat - hs) / flat, 0, 1) ** 1.15 * 0.42; lite = np.clip((hs - flat) / (1 - flat), 0, 1) * 0.22
    rgba = np.zeros((256, 256, 4), np.uint8)
    rgba[..., :3] = np.where((dark > 0)[..., None], SHADE, 255)
    rgba[..., 3] = (np.clip(np.where(dark > 0, dark, lite), 0, 1) * 255 * ~np.isnan(blk[256:512, 256:512])).astype(np.uint8)
    if not rgba[..., 3].any(): return None
    b = io.BytesIO(); Image.fromarray(rgba, "RGBA").save(b, "WEBP", quality=80, method=4); return b.getvalue()

out = sys.argv[1]; os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
entries = []
for z in ([] if "--mask-only" in sys.argv else range(Z0, Z1 + 1)):
    for x, y in tiles[z]:
        d = hillshade(z, x, y)
        if d: entries.append((zxy_to_tileid(z, x, y), d))
    print(f"relief z{z}: {sum(1 for t, _ in entries if t >= zxy_to_tileid(z, 0, 0))} tiles", flush=True)
entries.sort()
e7 = lambda v: int(v * 1e7)
def write_relief():
    with open(out, "wb") as f:
        w = Writer(f)
        for tid, d in entries: w.write_tile(tid, d)
        w.finalize({"tile_type": TileType.WEBP, "tile_compression": Compression.NONE, "min_zoom": Z0, "max_zoom": Z1,
                    "min_lon_e7": e7(122.5), "min_lat_e7": e7(23.5), "max_lon_e7": e7(146.5), "max_lat_e7": e7(46.0),
                    "center_zoom": 6, "center_lon_e7": e7(137.5), "center_lat_e7": e7(36.0)},
                   {"name": "Relief from GSI elevation tiles", "attribution": "国土地理院 標高タイル"})
    print("relief:", len(entries), "tiles |", round(os.path.getsize(out) / 1e6, 1), "MB")
if entries: write_relief()

# ---- land mask (z10) -------------------------------------------------------------------------------------------------------
import geopandas as gpd
from rasterio.features import shapes
from rasterio.transform import from_bounds
from shapely import union_all
from shapely.geometry import shape
z, W = 10, 40075016.686
from scipy.ndimage import label, maximum_filter, minimum_filter
polys = []
for x, y in tiles[z]:
    a = dem(z, x, y); m = ~np.isnan(a)
    # Lakes: the DEM gives a water surface one exact value (Biwa 84.6 m, Kasumigaura 0.2 m); farmland is never exactly flat
    # over 3×3 pixels at this resolution. Flat patches of 30+ pixels (≈0.4 km²) are water, not land.
    flat = (maximum_filter(np.nan_to_num(a, nan=-1e4), 3) - minimum_filter(np.nan_to_num(a, nan=-1e4), 3)) == 0
    lab, n = label(flat & m)
    if n:
        size = np.bincount(lab.ravel()); water = size >= 30; water[0] = False
        m &= ~water[lab]
    m = m.astype(np.uint8)
    t = W / 2 ** z; x0 = -W / 2 + x * t; y1 = W / 2 - y * t
    polys += [shape(g) for g, v in shapes(m, mask=m.astype(bool), transform=from_bounds(x0, y1 - t, x0 + t, y1, 256, 256)) if v == 1]
land = union_all(polys).simplify(40)
gpd.GeoDataFrame(geometry=[land], crs=3857).to_file("data/interim/dem_land.gpkg", driver="GPKG")
print("land mask:", len(polys), "pieces -> data/interim/dem_land.gpkg")

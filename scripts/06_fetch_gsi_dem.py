"""Fetch GSI dem_png tiles for a lon/lat bbox and mosaic to a GeoTIFF (EPSG:3857).

Tiles: https://cyberjapandata.gsi.go.jp/xyz/dem_png/{z}/{x}/{y}.png (国土地理院 標高タイル, DEM10B-based at z<=14).
Encoding: x = R*2^16 + G*2^8 + B; h = x*0.01 if x < 2^23, (x-2^24)*0.01 if x > 2^23, NaN if x == 2^23.
Usage: 06_fetch_gsi_dem.py z lon0 lat0 lon1 lat1 tile_dir out.tif
"""
import math, os, sys, time
import numpy as np, rasterio, requests
from PIL import Image
from rasterio.transform import from_origin
from pathlib import Path

z = int(sys.argv[1]); lon0, lat0, lon1, lat1 = map(float, sys.argv[2:6]); tdir, out = sys.argv[6:8]
os.makedirs(tdir, exist_ok=True)
def tx(lon): return int((lon + 180) / 360 * 2**z)
def ty(lat): r = math.radians(lat); return int((1 - math.asinh(math.tan(r)) / math.pi) / 2 * 2**z)
xs, ys = range(tx(lon0), tx(lon1) + 1), range(ty(lat1), ty(lat0) + 1)
arr = np.full((len(ys) * 256, len(xs) * 256), np.nan, dtype="float32")
s = requests.Session(); s.headers["User-Agent"] = "tokugawa-map research (personal, non-commercial)"
missing = 0
for j, y in enumerate(ys):
    for i, x in enumerate(xs):
        f = f"{tdir}/{z}_{x}_{y}.png"
        if not os.path.exists(f):
            r = s.get(f"https://cyberjapandata.gsi.go.jp/xyz/dem_png/{z}/{x}/{y}.png", timeout=30)
            time.sleep(0.2)
            if r.status_code == 404: missing += 1; continue  # all-sea tile
            r.raise_for_status(); Path(f).write_bytes(r.content)
        rgb = np.asarray(Image.open(f).convert("RGB")).astype("int64")
        v = rgb[..., 0] * 65536 + rgb[..., 1] * 256 + rgb[..., 2]
        h = np.where(v < 2**23, v * 0.01, (v - 2**24) * 0.01).astype("float32")
        h[v == 2**23] = np.nan
        arr[j*256:(j+1)*256, i*256:(i+1)*256] = h
R = 6378137.0; size = 2 * math.pi * R / 2**z
west, north = xs[0] * size - math.pi * R, math.pi * R - ys[0] * size
with rasterio.open(out, "w", driver="GTiff", width=arr.shape[1], height=arr.shape[0], count=1, dtype="float32",
                   crs="EPSG:3857", transform=from_origin(west, north, size / 256, size / 256), nodata=np.nan, compress="deflate") as d:
    d.write(arr, 1)
print("tiles", len(xs) * len(ys), "missing(sea)", missing, "shape", arr.shape, "range", np.nanmin(arr), np.nanmax(arr))

"""Web export for one region: vector tiles (PMTiles), hillshade overlay, lazy-loaded holder details.

Outputs into <out_dir>:
  region.pmtiles   MVT tiles, gzip, z6–13. Layers (and the zooms they exist at):
                     land 6–13, provinces 6–13, blocks 6–9 (dissolved largest-holder blocks),
                     villages 10–13 (one feature per Honda polygon unit; nm = kanji names, rm = romaji), districts 9–13
  hillshade.png    RGBA shade/highlight overlay in Web Mercator, transparent over sea; corners in meta.json
  details.json     per polygon unit: villages, readings, romaji, every holding record (holder, type, tenure,
                   kokudaka, 預所 administrator); plus holder entities (house, status, 表高, lord) – fetched on first click
  meta.json        legend classes + colours, castle points, district/province label points, hillshade corners
Tiles are cut with tippecanoe when it is installed, else with a Python fallback (shapely + mapbox-vector-tile);
pass --python-tiler to force the fallback.
Usage: 14_build_web.py <layers.gpkg> <dem_3857.tif> <focus 国名> <out_dir> [--python-tiler]
"""
import gzip, json, math, os, shutil, subprocess, sys, tempfile
import geopandas as gpd, mercantile, numpy as np, pandas as pd, rasterio
import mapbox_vector_tile as mvt
from PIL import Image
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer
from rasterio.features import rasterize
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds
from shapely import STRtree, box, make_valid, MultiPolygon, Polygon
from shapely.geometry import mapping
from pathlib import Path

def polygonal(g):
    """Polygon parts only. The MVT encoder drops a GeometryCollection whole: that is what make_valid returns for a polygon
    that turned invalid when snapped to the tile grid, and it blanked whole land tiles at z10 (inland drawn as sea)."""
    if g.geom_type in ("Polygon", "MultiPolygon"): return g
    parts = [x for x in getattr(g, "geoms", []) for x in ([x] if x.geom_type == "Polygon" else getattr(x, "geoms", []) if x.geom_type == "MultiPolygon" else [])]
    return MultiPolygon(parts) if parts else Polygon()

gpkg, dem_path, focus, out = sys.argv[1:5]
os.makedirs(out, exist_ok=True)
L = {n: gpd.read_file(gpkg, layer=n).to_crs(3857) for n in ["villages", "land", "provinces", "districts", "holder_blocks", "castles", "frame"]}

# ---- classes (same palette as 08_render_region.py) -------------------------------------------------------------
# Five distinct hues for the domains holding the most kokudaka (as largest holder) in the focus province; the rest by type.
NAMES = pd.read_csv("data/processed/names_en.csv")
DOM = NAMES[NAMES.kind == "domain"]
DOM_SHORT, DOM_FULL = DOM.set_index("ja").short, DOM.set_index("ja").en
_f = L["villages"][L["villages"].focus & (L["villages"].type1 == "domain")]
HUES = ["#8fb0c9", "#86b8ad", "#b9bd7c", "#cf9aa6", "#b8956c"]
TOP = {h: (f"d{i}", c, f"{DOM_SHORT.get(h, h)} Domain", h)
       for i, (h, c) in enumerate(zip(_f.groupby("holder1").koku_total.sum().nlargest(5).index, HUES))}
TYPES = [("shogunal", "#a996bf", "Shogunal land (bakuryō)", "幕領"), ("hatamoto", "#dcae94", "Hatamoto fiefs", "旗本知行"),
         ("religious", "#a9c09a", "Temple & shrine land", "寺社領"), ("gosankyo", "#e3c57e", "Hitotsubashi house", "一橋家領"),
         ("domain", "#cdbf9b", "Other domains", "その他の藩領"), ("kotai_yoriai", "#d9a3b4", "Kōtai-yoriai houses", "交代寄合"),
         ("imperial", "#e8d77a", "Imperial & court land", "皇室・公家領"), ("court_noble", "#e8d77a", "Imperial & court land", "皇室・公家領"),
         ("other", "#bdb6a6", "Other / unknown", "その他・不明"), ("unknown", "#bdb6a6", "Other / unknown", "その他・不明")]
def cls(holder, htype):
    if holder in TOP: return TOP[holder][0]
    return htype if isinstance(htype, str) else "unknown"
SPLIT_MIN = 0.15
classes = [{"id": k, "color": c, "en": en, "ja": ja, "group": "domain"} for k, c, en, ja in TOP.values()] + \
          [{"id": k, "color": c, "en": en, "ja": ja, "group": "type"} for k, c, en, ja in TYPES]

# ---- layer tables ---------------------------------------------------------------------------------------------------
v = L["villages"]
foc = v[v.focus].copy()
foc["c1"] = [cls(h, t) for h, t in zip(foc.holder1, foc.type1)]
foc["c2"] = [cls(h, t) if isinstance(h, str) and s >= SPLIT_MIN else "" for h, t, s in zip(foc.holder2, foc.type2, foc.share2.fillna(0))]
foc["nm"] = foc.村名.fillna("")
_V = pd.read_csv("data/processed/villages.csv", usecols=["AID", "romaji"]).dropna().groupby("AID").romaji.agg(" · ".join)
foc["rm"] = foc.AID.map(_V).fillna("")
foc["koku"] = foc.koku_total.fillna(0).round().astype(int)
foc["nh"] = foc.n_holders.fillna(0).astype(int)
villages = foc[["AID", "c1", "c2", "nm", "rm", "koku", "nh", "geometry"]].rename(columns={"AID": "aid"})
blocks = L["holder_blocks"].copy(); blocks["c1"] = [cls(h, t) for h, t in zip(blocks.holder1, blocks.type1)]
blocks = blocks[["c1", "geometry"]]
prov = L["provinces"].copy(); prov["focus"] = (prov.国名 == focus).astype(int); prov = prov[["国名", "focus", "geometry"]]
dist = L["districts"][["郡名", "geometry"]]
land = L["land"][["geometry"]]
SPEC = {"land": (land, 6, 13), "provinces": (prov, 6, 13), "blocks": (blocks, 6, 9), "villages": (villages, 10, 13), "districts": (dist, 9, 13)}

# ---- tiling ----------------------------------------------------------------------------------------------------------
# tippecanoe when installed (Ubuntu package `tippecanoe`); it simplifies with shared borders kept consistent between
# neighbouring villages. Nothing is dropped: every feature is kept at every zoom in its layer's range.
fb = L["frame"].to_crs(4326).total_bounds
def tile_tippecanoe():
    # One tippecanoe run per layer (each with its own zoom range), merged with tile-join. Per-feature
    # "tippecanoe": {minzoom, maxzoom} keys would avoid the extra runs, but tippecanoe 2.49 then dropped ~85% of village
    # polygons at every zoom.
    tmp = tempfile.mkdtemp(prefix="tiles_")
    parts = []
    for name, (g, z0, z1) in SPEC.items():
        f = f"{tmp}/{name}.geojsonl"
        with open(f, "w", encoding="utf-8") as fh:
            for rec, geom in zip(g.drop(columns="geometry").to_dict("records"), g.to_crs(4326).geometry):
                if geom is None or geom.is_empty: continue
                fh.write(json.dumps({"type": "Feature", "properties": {k: (None if pd.isna(v) else v.item() if hasattr(v, "item") else v) for k, v in rec.items()},
                                     "geometry": mapping(geom)}, ensure_ascii=False) + "\n")
        parts.append(f"{tmp}/{name}.pmtiles")
        subprocess.run(["tippecanoe", "-o", parts[-1], "--force", "--quiet", "-P", f"-Z{z0}", f"-z{z1}", "-l", name,
                        "--detect-shared-borders", "--no-feature-limit", "--no-tile-size-limit", "--no-tiny-polygon-reduction", f],
                       check=True)
    subprocess.run(["tile-join", "-o", f"{out}/region.pmtiles", "--force", "--quiet", "--no-tile-size-limit",
                    "-n", f"{focus} village holdings 1868", "-A", "CODH / Honda / Rekihaku / MAFF / GSI"] + parts, check=True)
    shutil.rmtree(tmp)
    print("tiles (tippecanoe):", "| size MB:", round(os.path.getsize(f"{out}/region.pmtiles") / 1e6, 2))

def tile_python():
    """Fallback tiler (shapely + mapbox-vector-tile + pmtiles writer) for machines without tippecanoe."""
    W = 2 * math.pi * 6378137
    def tol(z): return W / 2 ** z / 4096 * 0.8           # ~0.8 tile units
    simp = {}                                             # (layer, z) -> (geoms, props, tree)
    for name, (g, z0, z1) in SPEC.items():
        for z in range(z0, z1 + 1):
            geoms = [make_valid(x.simplify(tol(z), preserve_topology=True)) for x in g.geometry]
            props = g.drop(columns="geometry").to_dict("records")
            simp[(name, z)] = (geoms, props, STRtree(geoms))
    entries = []
    for t in mercantile.tiles(*fb, zooms=list(range(6, 14))):
        b = mercantile.xy_bounds(t); pad = (b.right - b.left) * 64 / 4096
        clipbox = box(b.left - pad, b.bottom - pad, b.right + pad, b.top + pad)
        layers = []
        for name, (_, z0, z1) in SPEC.items():
            if not z0 <= t.z <= z1: continue
            geoms, props, tree = simp[(name, t.z)]
            feats = []
            for i in tree.query(clipbox, predicate="intersects"):
                gi = polygonal(geoms[i].intersection(clipbox))
                if gi.is_empty or gi.area == 0: continue
                feats.append({"geometry": gi, "properties": props[i]})
            if feats: layers.append({"name": name, "features": feats})
        if not layers: continue
        data = mvt.encode(layers, default_options={"quantize_bounds": (b.left, b.bottom, b.right, b.top), "extents": 4096,
                                                   "on_invalid_geometry": lambda g: polygonal(make_valid(g))})
        entries.append((zxy_to_tileid(t.z, t.x, t.y), gzip.compress(data, mtime=0)))
    entries.sort()
    with open(f"{out}/region.pmtiles", "wb") as f:
        w = Writer(f)
        for tid, data in entries: w.write_tile(tid, data)
        e7 = lambda x: int(x * 1e7)
        w.finalize({"tile_type": TileType.MVT, "tile_compression": Compression.GZIP,
                    "min_lon_e7": e7(fb[0]), "min_lat_e7": e7(fb[1]), "max_lon_e7": e7(fb[2]), "max_lat_e7": e7(fb[3]),
                    "center_zoom": 9, "center_lon_e7": e7((fb[0] + fb[2]) / 2), "center_lat_e7": e7((fb[1] + fb[3]) / 2)},
                   {"name": f"{focus} village holdings 1868", "vector_layers": [{"id": n, "fields": {}} for n in SPEC],
                    "attribution": "CODH / Honda / Rekihaku / MAFF / GSI"})
    print("tiles:", len(entries), "| size MB:", round(os.path.getsize(f"{out}/region.pmtiles") / 1e6, 2))

tile_tippecanoe() if shutil.which("tippecanoe") and "--python-tiler" not in sys.argv else tile_python()

# ---- hillshade overlay (Web Mercator, transparent over sea) -------------------------------------------------------------
x0, y0, x1, y1 = L["frame"].total_bounds
with rasterio.open(dem_path) as src:
    win = from_bounds(x0, y0, x1, y1, src.transform)
    dem = src.read(1, window=win); tr = src.window_transform(win)
step = max(1, math.ceil(max(dem.shape) / 2600)); dem = dem[::step, ::step]
res = abs(tr.a) * step * math.cos(math.radians(35.8))   # ground metres per pixel at Musashi's latitude
z = np.nan_to_num(dem, nan=0.0) * 1.8
gy, gx = np.gradient(z, res); slope = np.arctan(np.hypot(gx, gy)); aspect = np.arctan2(-gx, gy)
az, alt = np.radians(315), np.radians(42); flat = np.sin(alt)
hs = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect), 0, 1)
dark = np.clip((flat - hs) / flat, 0, 1) ** 1.15 * 0.42; lite = np.clip((hs - flat) / (1 - flat), 0, 1) * 0.22
h, wd = dem.shape
gt = rasterio.transform.from_bounds(x0, y0, x1, y1, wd, h)
on_land = rasterize([(g, 1) for g in land.geometry], out_shape=(h, wd), transform=gt, fill=0).astype(bool) & ~np.isnan(dem)
rgba = np.zeros((h, wd, 4), np.uint8)
shade_rgb = np.array([61, 47, 34]); a = np.where(dark > 0, dark, lite)
rgba[..., :3] = np.where((dark > 0)[..., None], shade_rgb, 255)
rgba[..., 3] = (np.clip(a, 0, 1) * 255 * on_land).astype(np.uint8)
Image.fromarray(rgba, "RGBA").save(f"{out}/hillshade.png", optimize=True)
lon0, lat0, lon1, lat1 = transform_bounds(3857, 4326, x0, y0, x1, y1)
corners = [[lon0, lat1], [lon1, lat1], [lon1, lat0], [lon0, lat0]]
print("hillshade:", rgba.shape, "| MB:", round(os.path.getsize(f"{out}/hillshade.png") / 1e6, 2))

# ---- details (lazy) ------------------------------------------------------------------------------------------------------
H = pd.read_csv("data/processed/holdings.csv"); V = pd.read_csv("data/processed/villages.csv"); E = pd.read_csv("data/processed/holder_entities.csv")
aids = set(villages.aid)
H = H[H.AID.isin(aids)]; V = V[V.AID.isin(aids)]
cen = foc.set_index("AID").geometry.representative_point().to_crs(4326)
det = {}
for aid, vg in V.groupby("AID"):
    vs = []
    for _, r in vg.iterrows():
        hh = H[H.VID == r.VID].sort_values("kokudaka", ascending=False)
        vs.append({"n": r.村名, "y": r.よみ if isinstance(r.よみ, str) else "", "r": r.romaji if isinstance(r.romaji, str) else "",
                   "ra": int(r.romaji_auto), "k": round(float(r.koku_total or 0), 3),
                   "h": [[x.entity_id, x.holder_name if isinstance(x.holder_name, str) and x.holder_name else x.honda_holder,
                          x.tenure, round(float(x.kokudaka), 3), x.administered_by_text if isinstance(x.administered_by_text, str) else ""]
                         for x in hh.itertuples()]})
    p = cen.get(aid)
    det[aid] = {"g": vg.郡名.iloc[0], "c": [round(p.x, 5), round(p.y, 5)] if p is not None else None, "v": vs}
ents = E[E.entity_id.isin(H.entity_id)].copy()
# English: method code k = reading from source kana, h = hand-written, l = language-model reading, a = automatic (pykakasi)
MCODE = {"source_kana": "k", "manual": "h", "llm": "l", "machine": "a"}
by_key = {(r.kind, r.key): r for r in NAMES.itertuples()}
def en_of(kind, key):
    r = by_key.get((kind, key))
    return [r.en, MCODE[r.method]] if r is not None and isinstance(r.en, str) and r.en else None
used = set(H.holder_name.dropna()) | set(H.administered_by_text.dropna()) | set(ents.name)
names_en = {}
for k in used:
    e = en_of("name", k) or en_of("category", k)
    if e: names_en[k] = e
ent = {}
for r in ents.itertuples():
    ent[r.entity_id] = {"name": r.name, "type": r.holder_type,
                        "cls": cls(r.honda_holder, r.holder_type),
                        "house": r.house if isinstance(r.house, str) else "", "status": r.status if isinstance(r.status, str) else "",
                        "omotedaka": None if pd.isna(r.omotedaka) else float(r.omotedaka),
                        "lord": r.lord_1868 if isinstance(r.lord_1868, str) else "",
                        "nv": int(r.n_villages), "koku": round(float(r.kokudaka)), "generic": bool(r.generic_name) if not pd.isna(r.generic_name) else False,
                        "en": en_of("domain", r.entity_id) or en_of("category", r.name) or en_of("name", r.name),
                        "house_en": (en_of("house", r.house) or [""])[0] if isinstance(r.house, str) else "",
                        "lord_en": (en_of("lord", r.lord_1868) or [""])[0] if isinstance(r.lord_1868, str) else ""}
Path(f"{out}/details.json").write_text(json.dumps({"units": det, "entities": ent, "names_en": names_en}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("details units:", len(det), "| entities:", len(ent), "| MB:", round(os.path.getsize(f"{out}/details.json") / 1e6, 2))

# ---- meta: legend, castles, labels -----------------------------------------------------------------------------------------
lords = pd.read_csv("data/interim/han_lords.csv").set_index("holder_id")
present = set(pd.read_csv("data/interim/holders.csv").holder_id)
c = L["castles"][L["castles"].藩ID.isin(present)].to_crs(4326)
V_FOCUS_ID = pd.read_csv("data/processed/villages.csv", usecols=["国ID", "国名"]).query("国名 == @focus").国ID.iloc[0]   # districts are keyed by 郡ID
DIST_EN = NAMES[(NAMES.kind == "district") & (NAMES.key.str[:3] == V_FOCUS_ID)].drop_duplicates("ja").set_index("ja").en; PROV_EN = NAMES[NAMES.kind == "province"].set_index("ja").en
HOUSE_EN = NAMES[NAMES.kind == "house"].set_index("ja").en; LORD_EN = NAMES[NAMES.kind == "lord"].set_index("ja").en
DOM_ID = DOM.set_index("key")
castles = []
for _, r in c.iterrows():
    lo = lords.loc[r.藩ID] if r.藩ID in lords.index else None
    good = lo is not None and lo.parse in ("ok", "reviewed", "reviewed_partial")
    castles.append({"id": r.藩ID, "ja": r.藩名, "en": DOM_ID.short.get(r.藩ID, ""), "en_full": DOM_ID.en.get(r.藩ID, ""), "site": r["代表点名（現代）"],
                    "lon": round(r.geometry.x, 5), "lat": round(r.geometry.y, 5),
                    "house": lo.house if good and isinstance(lo.house, str) else "", "status": lo.status if good and isinstance(lo.status, str) else "",
                    "omotedaka": float(lo.omotedaka) if good and not pd.isna(lo.omotedaka) else None,
                    "lord": lo.lord_1868 if good and isinstance(lo.get("lord_1868"), str) else ""})
    castles[-1]["house_en"] = HOUSE_EN.get(castles[-1]["house"], ""); castles[-1]["lord_en"] = LORD_EN.get(castles[-1]["lord"], "")
dl = L["districts"].copy(); dl["geometry"] = dl.representative_point(); dl = dl.to_crs(4326)
pl = L["provinces"].copy(); pl["geometry"] = pl.representative_point(); pl = pl.to_crs(4326)
meta = {"focus": focus, "focus_en": PROV_EN.get(focus, focus), "bounds": [round(x, 5) for x in fb], "split_min": SPLIT_MIN, "classes": classes,
        "hillshade": corners, "castles": castles,
        "districts": [{"ja": r.郡名, "en": DIST_EN.get(r.郡名, ""), "lon": round(r.geometry.x, 5), "lat": round(r.geometry.y, 5)} for r in dl.itertuples()],
        "provinces": [{"ja": r.国名, "en": PROV_EN.get(r.国名, ""), "lon": round(r.geometry.x, 5), "lat": round(r.geometry.y, 5)} for r in pl.itertuples()],
        "edo": [139.7528, 35.6852]}
Path(f"{out}/meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("castles:", len(castles))

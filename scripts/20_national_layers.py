"""National layers for the web map (the national counterpart of 07_region_layers.py), EPSG:3857.

Holder resolution as in 07: individual holder entities from 12_enrich.py, 除地 (exempt plots) not counted.
Provinces are labelled as on the snapshot date, Keiō 4/1/1 (25 Jan 1868): the data use the Meiji split of 慶応4年12月
(陸奥 → 陸奥・陸中・陸前・磐城・岩代, 出羽 → 羽前・羽後), so those are merged back into 陸奥 and 出羽; the split is kept as a
secondary layer.
Layers in <out.gpkg>:
  villages   one feature per polygon unit: largest/second holder (key, type, share), all fief holders (hs, "|"-joined),
             koku_total, n_holders, province (original and Meiji), district ID
  blocks     units dissolved by largest holder (low-zoom fill)
  land       provinces (kind p) + MAFF settlements assigned to no village (kind u), as separate pieces: no national union
  outside    land with no village or settlement: DEM land mask (21_relief.py) minus MAFF land, opened by 300 m to drop
             coastline slivers; ≥ 1 km². City cores (Edo, Osaka, Kyoto…), Ezo, Ryukyu, Ogasawara
  provinces  units dissolved by province as of 1868-01; meiji: the seven Meiji provinces of the former 陸奥・出羽
  districts  units dissolved by 郡ID
  castles    CODH 藩代表点 for domains that hold land in the register
Usage: 20_national_layers.py <out.gpkg> [--resume] [--redo <layer> …]
  By default every layer is rebuilt. --resume keeps layers already in out.gpkg (to finish an interrupted build);
  --redo implies --resume and rebuilds the named layers only. Use either only when holdings.csv has not changed.
"""
import glob, sys, time
import geopandas as gpd, numpy as np, pandas as pd
from shapely import union_all

out = sys.argv[1]
I, R = "data/interim", "data/raw"
T = time.time()
def log(*a): print(f"[{time.time() - T:5.0f}s]", *a, flush=True)
OLD = {"陸奥": "陸奥", "陸中": "陸奥", "陸前": "陸奥", "磐城": "陸奥", "岩代": "陸奥", "羽前": "出羽", "羽後": "出羽"}

v = gpd.read_file(f"{I}/village_units.gpkg").to_crs(3857)
v["geometry"] = v.geometry.make_valid()
log("units", len(v))

# ---- holders per unit ------------------------------------------------------------------------------------------------
rec = pd.read_csv("data/processed/holdings.csv")
rec = rec[rec.tenure != "exempt"]
hk = (rec.groupby(["AID", "entity_id", "holder_type"], as_index=False)
         .agg(kokudaka=("kokudaka", "sum"), n=("kokudaka", "size"))
         .sort_values(["AID", "kokudaka", "n"], ascending=[True, False, False]))
hk["rank"] = hk.groupby("AID").cumcount()
tot = hk.groupby("AID").kokudaka.sum()
first, second = hk[hk["rank"] == 0].set_index("AID"), hk[hk["rank"] == 1].set_index("AID")
agg = pd.DataFrame({"key1": first.entity_id, "type1": first.holder_type, "key2": second.entity_id, "type2": second.holder_type,
                    "share1": first.kokudaka / tot, "share2": second.kokudaka / tot, "koku_total": tot,
                    "n_holders": hk.groupby("AID").size(),
                    "hs": hk.groupby("AID").entity_id.agg(lambda s: "|" + "|".join(s) + "|")}).reset_index()
v = v.merge(agg, on="AID", how="left")
v["prov"] = v.国名.map(lambda p: OLD.get(p, p)); v["prov_meiji"] = v.国名
log("holders joined; units without records:", v.key1.isna().sum())

def clean(g, d=15.0):
    """Close hairline slivers between neighbouring polygons (buffer out, then in), as in 07."""
    g["geometry"] = g.geometry.buffer(d, join_style="mitre").buffer(-d, join_style="mitre")
    return g
def dissolve(by, cols):
    d = v.dissolve(by=by, aggfunc="first").reset_index()[[by] + cols + ["geometry"]]
    return clean(d)

# Each layer is written as soon as it is built, so an interrupted build can resume (--resume). A plain run starts from
# an empty file: keeping old layers by default let a rerun after a data fix silently ship stale holders. (A national
# build peaks at ~5 GB with the unit table loaded.)
import os, pyogrio
resume = "--resume" in sys.argv or "--redo" in sys.argv
if not resume and os.path.exists(out): os.remove(out)
done = set(pyogrio.list_layers(out)[:, 0]) if os.path.exists(out) else set()
done -= set(sys.argv[sys.argv.index("--redo") + 1:]) if "--redo" in sys.argv else set()   # --redo land outside …
def layer(name, make):
    if name in done: log("kept", name); return gpd.read_file(out, layer=name)
    g = make(); g.to_file(out, layer=name, driver="GPKG"); log(name, len(g)); return g

layer("blocks", lambda: dissolve("key1", ["type1"]))
prov = layer("provinces", lambda: dissolve("prov", []))
layer("meiji", lambda: clean(v[v.国名.isin(OLD)].dissolve(by="国名").reset_index()[["国名", "geometry"]]))
layer("districts", lambda: dissolve("郡ID", ["郡名", "prov"]))

keep = ["AID", "国ID", "郡ID", "郡名", "国名", "prov", "prov_meiji", "村名", "村数", "key1", "type1", "key2", "type2",
        "share1", "share2", "koku_total", "n_holders", "hs", "geometry"]
layer("villages", lambda: v[keep])
del v; import gc; gc.collect()                                         # the unit table is ~2 GB; free it before land

# ---- land and land outside the register --------------------------------------------------------------------------------
# No national union (it ran a 13 GB machine out of memory). Land is tiled as separate pieces that fill identically:
# the dissolved provinces (kind "p", whose outline is drawn as coast) plus the MAFF settlements Honda assigned to no
# village (kind "u"; "x" for Hokkaidō and Okinawa, outside the register), read one prefecture file at a time.
def make_land():
    keys = set(pd.read_csv(f"{R}/honda_kyudaka/repo/02_kyudaka_v2.01/01_Data/03_KEY_AID.csv", dtype=str).KEY)
    nov = []
    for f in sorted(glob.glob(f"{I}/maff_extract/*/*/rcom.shp")):
        m = gpd.read_file(f, columns=["KEY"]); m = m[~m.KEY.isin(keys)]
        # prefecture files 01 (Hokkaidō = Ezo) and 47 (Okinawa = Ryūkyū) lie wholly outside the register: kind "x"
        m["kind"] = "x" if f.split("MA0001_2015_2015_")[1][:2] in ("01", "47") else "u"
        if len(m): nov.append(gpd.GeoDataFrame(m, crs="EPSG:4612").to_crs(3857))
    nov = pd.concat(nov); nov["geometry"] = nov.geometry.make_valid()
    log("unassigned settlements", len(nov))
    return gpd.GeoDataFrame(pd.concat([prov[["geometry"]].assign(kind="p"), nov[["kind", "geometry"]]]), crs=3857).reset_index(drop=True)
land = layer("land", make_land)
dem = gpd.read_file(f"{I}/dem_land.gpkg").to_crs(3857).geometry.iloc[0]
# Close hairline gaps along the edges of the z10 elevation tiles the mask was traced from (they showed as sea-coloured
# straight lines through the land at low zoom)
dem = dem.buffer(150, join_style="mitre").buffer(-150, join_style="mitre")
def make_outside():
    # DEM land minus village land, cell by cell (1° with a 2 km margin so the opening is not cut at cell edges)
    from shapely import box, intersection
    from shapely.strtree import STRtree
    tree = STRtree(land.geometry.values)
    pieces = []
    x0, y0, x1, y1 = dem.bounds; step = 111_000
    for gx in np.arange(x0, x1, step):
        for gy in np.arange(y0, y1, step):
            cell, big = box(gx, gy, gx + step, gy + step), box(gx - 2000, gy - 2000, gx + step + 2000, gy + step + 2000)
            d = intersection(dem, big)
            if d.is_empty: continue
            near = land.geometry.values[tree.query(big)]
            rest = d.difference(union_all([intersection(g, big) for g in near])) if len(near) else d
            rest = rest.buffer(-300).buffer(300)                       # opening: drops slivers along modern coastlines
            rest = intersection(rest, cell)
            if not rest.is_empty: pieces.append(rest)
    o = gpd.GeoDataFrame(geometry=[union_all(pieces)], crs=3857).explode(index_parts=False)
    o = o[o.area >= 1e6].reset_index(drop=True)
    log("outside km²", round(o.area.sum() / 1e6))
    return o
layer("outside", make_outside)
# low-zoom land: DEM land (lakes removed) – simpler and gapless at country scale
layer("lowland", lambda: gpd.GeoDataFrame(geometry=[dem.simplify(200)], crs=3857))

# ---- castles ----------------------------------------------------------------------------------------------------------
pts = pd.read_html(f"{R}/codh_han_point/han_point_index.html")[0]
pts.columns = [c[0] for c in pts.columns]
E = pd.read_csv("data/processed/holder_entities.csv")
pts = pts[pts.藩ID.isin(E[E.holder_type == "domain"].entity_id)].drop_duplicates("藩ID")
layer("castles", lambda: gpd.GeoDataFrame(pts, geometry=gpd.points_from_xy(pts.経度, pts.緯度), crs="EPSG:6668").to_crs(3857))
log("domains:", (E.holder_type == "domain").sum())
log("written", out)

"""Render-ready layers for one region frame (all village units in the frame; focus province flagged).

Holder resolution: uses individual holder entities from 12_enrich.py (each hatamoto / religious institution
separately; shogunal intendancies are one holder, the shogunate). 除地 exempt plots are not counted as holders.
Usage: 07_region_layers.py <focus 国名> lon0 lat0 lon1 lat1 <epsg> <out.gpkg>
"""
import glob, sys
import geopandas as gpd, pandas as pd
from shapely.geometry import box

focus = sys.argv[1]; bbox = tuple(map(float, sys.argv[2:6])); epsg = int(sys.argv[6]); out = sys.argv[7]
I, R = "data/interim", "data/raw"
frame = gpd.GeoDataFrame(geometry=[box(*bbox)], crs="EPSG:6668")
v = gpd.read_file(f"{I}/village_units.gpkg", bbox=bbox)
# Individual holder entities from 12_enrich.py; 除地 (exempt plots) are not lordships and are excluded here.
rec = pd.read_csv("data/processed/holdings.csv")
rec = rec[rec.AID.isin(v.AID) & (rec.tenure != "exempt")].rename(columns={"honda_holder": "holder", "entity_id": "holder_key"})
hk = (rec.groupby(["AID", "holder_key", "holder_name", "holder", "holder_type"], as_index=False, dropna=False)
         .agg(kokudaka=("kokudaka", "sum"), n=("kokudaka", "size"))
         .sort_values(["AID", "kokudaka", "n"], ascending=[True, False, False]))
hk["rank"] = hk.groupby("AID").cumcount()
first = hk[hk["rank"] == 0].set_index("AID")
second = hk[hk["rank"] == 1].set_index("AID")
agg = pd.DataFrame({
    "holder1": first.holder, "type1": first.holder_type, "key1": first.holder_key,
    "holder2": second.holder, "type2": second.holder_type,
    "n_holders": hk.groupby("AID").size(),
    "koku_total": hk.groupby("AID").kokudaka.sum(),
    "share1": first.kokudaka / hk.groupby("AID").kokudaka.sum(),
    "share2": second.kokudaka / hk.groupby("AID").kokudaka.sum(),
    "holders_txt": hk.groupby("AID").apply(lambda d: " / ".join(f"{k}:{x:.0f}" for k, x in zip(d.holder_name, d.kokudaka)), include_groups=False),
}).reset_index()
v = v.merge(agg, on="AID", how="left")
v["focus"] = v.国名 == focus
v = v.to_crs(epsg); v["geometry"] = v.geometry.make_valid()
print("units in frame", len(v), "| focus", v.focus.sum(), "| split (n_holders>1) in focus:", (v.focus & (v.n_holders > 1)).sum())

# Land: union of ALL MAFF settlements intersecting the frame (incl. ones Honda assigned to no village).
maff = pd.concat([gpd.read_file(f, bbox=bbox, columns=["KEY"]) for f in sorted(glob.glob(f"{I}/maff_extract/*/*/rcom.shp"))])
maff = gpd.GeoDataFrame(maff, crs="EPSG:4612")
nov = maff[~maff.KEY.isin(pd.read_csv(f"{R}/honda_kyudaka/repo/02_kyudaka_v2.01/01_Data/03_KEY_AID.csv", dtype=str).KEY)]
land = gpd.GeoDataFrame(geometry=[maff.geometry.make_valid().union_all()], crs=maff.crs).to_crs(epsg)
nov = nov.to_crs(epsg); nov["geometry"] = nov.geometry.make_valid()

def clean(g, d=15.0):
    """Close hairline slivers between MAFF polygons from different prefecture files (closing = buffer out, then in)."""
    g["geometry"] = g.geometry.buffer(d, join_style="mitre").buffer(-d, join_style="mitre")
    return g
land = clean(land, 30.0)
prov = clean(v.dissolve(by="国名").reset_index()[["国名", "geometry"]])
gun = clean(v[v.focus].dissolve(by="郡名").reset_index()[["郡名", "geometry"]])
own = clean(v[v.focus].dissolve(by="key1").reset_index()[["key1", "holder1", "type1", "geometry"]])

pts = pd.read_html(f"{R}/codh_han_point/han_point_index.html")[0]
pts.columns = [c[0] for c in pts.columns]
castle = gpd.GeoDataFrame(pts, geometry=gpd.points_from_xy(pts.経度, pts.緯度), crs="EPSG:6668")
castle = castle[castle.within(frame.geometry[0])].to_crs(epsg)

for name, g in [("villages", v), ("land", land), ("unassigned_land", nov), ("provinces", prov), ("districts", gun),
                ("holder_blocks", own), ("castles", castle), ("frame", frame.to_crs(epsg))]:
    g.to_file(out, layer=name, driver="GPKG")
print("castles in frame:", castle.藩名.tolist())

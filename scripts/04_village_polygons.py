"""Dissolve MAFF 2015 農業集落 polygons into Honda village-territory units (AID) via 03_KEY_AID.csv.

Output geometry is EPSG:4612 (JGD2000, as MAFF ships it). No boundary is drawn by us: each AID polygon
is exactly the union of the MAFF settlements Honda assigned to it.
"""
import glob, sys
import geopandas as gpd
import pandas as pd

maff_dir, honda_dir, out = sys.argv[1:4]
g = pd.concat([gpd.read_file(f, columns=["KEY", "PREF", "PREF_NAME", "CITY_NAME", "RCOM_NAME"])
               for f in sorted(glob.glob(f"{maff_dir}/*/*/rcom.shp"))], ignore_index=True)
g = gpd.GeoDataFrame(g, crs=gpd.read_file(glob.glob(f"{maff_dir}/*/*/rcom.shp")[0], rows=1).crs)
print("MAFF settlements:", len(g), "unique KEY:", g.KEY.nunique(), "crs:", g.crs)
key = pd.read_csv(f"{honda_dir}/02_kyudaka_v2.01/01_Data/03_KEY_AID.csv", dtype=str)
dup = key[key.KEY.duplicated(keep=False)]
print("KEYs assigned to >1 AID:", dup.KEY.nunique(), dup.head(6).values.tolist())
j = g.merge(key, on="KEY", how="left")
print("MAFF settlements with no AID:", j.AID.isna().sum(), "by pref:", j[j.AID.isna()].PREF_NAME.value_counts().head(8).to_dict())
print("Honda KEYs missing from MAFF:", len(set(key.KEY) - set(g.KEY)))
j = j.dropna(subset=["AID"])
j["geometry"] = j.geometry.make_valid()
v = j.dissolve(by="AID", aggfunc={"KEY": "count"}).rename(columns={"KEY": "n_settlements"}).reset_index()
pg = pd.read_csv(f"{honda_dir}/02_kyudaka_v2.01/01_Data/02_Village_polygon_field_v2.csv", encoding="cp932", dtype=str)
v = v.merge(pg[["AID", "村数", "国ID", "国名", "郡ID", "郡名", "村名", "よみ"]], on="AID", how="left")
v["n_parts"] = v.geometry.apply(lambda x: len(getattr(x, "geoms", [x])))
print("AID polygons:", len(v), "| multipart:", (v.n_parts > 1).sum(), "| geom types:", v.geom_type.value_counts().to_dict())
v.to_file(out, driver="GPKG", layer="village_units")

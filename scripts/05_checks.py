"""Consistency checks: Honda points vs AID polygons, v1 vs v2 holder changes, random spot-check sample, diagnostic plot."""
import sys
import geopandas as gpd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

R, interim, renders = sys.argv[1:4]
v = gpd.read_file(f"{interim}/village_units.gpkg")
pt = pd.read_csv(f"{R}/02_kyudaka_v2.01/01_Data/01_Village_point_data_v2.csv", encoding="cp932", dtype=str)
va = pd.read_csv(f"{R}/02_kyudaka_v2.01/02_Appendix/04_RekihakuRecord_VID_AID.csv", encoding="cp932", dtype=str)
pt = pt.merge(va[["VID", "AID"]], on="VID", how="left")
p = gpd.GeoDataFrame(pt, geometry=gpd.points_from_xy(pt.Longitude.astype(float), pt.Latitude.astype(float)), crs="EPSG:6668")
p = p[p.geometry.x > 0].to_crs(v.crs)
hit = p.merge(v[["AID", "geometry"]].rename(columns={"geometry": "poly"}), on="AID", how="inner")
inside = gpd.GeoSeries(hit.poly, crs=v.crs).contains(gpd.GeoSeries(hit.geometry, crs=v.crs))
print(f"points with AID polygon: {len(hit)} | point inside its own polygon: {inside.mean():.1%}")
print("villages without AID (no polygon):", pt.AID.isna().sum(), "| zero-coordinate villages:", (pt.Longitude.astype(float) == 0).sum())

v1 = pd.read_csv(f"{R}/01_kyudaka_v1.01/01_Data/01_Village_point_data.csv", encoding="cp932", dtype=str)
hc = [c for c in pt.columns if c.startswith("領分")]
s1 = v1.set_index("VID")[hc].apply(lambda r: "|".join(sorted(r.dropna())), axis=1)
s2 = pt.set_index("VID")[hc].apply(lambda r: "|".join(sorted(r.dropna())), axis=1)
ch = (s1.reindex(s2.index) != s2)
print(f"villages whose holder set changed v1->v2: {ch.sum()} ({ch.mean():.1%})")
print(pd.DataFrame({"v1": s1, "v2": s2})[ch.reindex(s1.index, fill_value=False)].value_counts().head(8).to_string())

hold = pd.read_csv(f"{interim}/holdings_v2.csv")
samp = hold.sample(20, random_state=1868).merge(pt[["VID", "国名", "郡名", "村名", "よみ", "相給"]], on="VID")
samp.to_csv(f"{interim}/spotcheck_sample.csv", index=False)
print(samp[["VID", "国名", "郡名", "村名", "holder", "kokudaka", "相給"]].to_string())

# Diagnostic only (not a styled render): dominant holder type per AID polygon.
rec = hold.merge(va[["VID", "AID"]], on="VID")
dom = rec.sort_values("kokudaka").groupby("AID").tail(1)[["AID", "holder_type"]]
nh = rec.groupby("AID").holder.nunique().rename("n_holders")
vv = v.merge(dom, on="AID", how="left").merge(nh, on="AID", how="left")
colors = {"domain": "#c9b48a", "shogunal": "#7a4f9e", "hatamoto": "#d9534f", "religious": "#3b8b5a", "gosankyo": "#e8a33d",
          "kotai_yoriai": "#e07b9a", "imperial": "#e6d84a", "court_noble": "#e6d84a", "other": "#999", "unknown": "#555"}
fig, ax = plt.subplots(figsize=(14, 14), dpi=110)
for t, c in colors.items():
    vv[vv.holder_type == t].plot(ax=ax, color=c, linewidth=0, label=t)
ax.set_xlim(129, 142.5); ax.set_ylim(30.8, 41.6); ax.set_axis_off(); ax.legend(loc="lower right")
ax.set_title("DIAGNOSTIC: dominant holder type per village unit (Honda v2, by kokudaka)")
fig.savefig(f"{renders}/diag_holder_type_japan.png", bbox_inches="tight"); print("saved diag")

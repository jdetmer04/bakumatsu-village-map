"""Inspect Honda v2 village data: holders, split villages, polygon groups, kokudaka availability."""
import sys
import pandas as pd

R = sys.argv[1]  # path to honda repo
pt = pd.read_csv(f"{R}/02_kyudaka_v2.01/01_Data/01_Village_point_data_v2.csv", encoding="cp932", dtype=str)
pg = pd.read_csv(f"{R}/02_kyudaka_v2.01/01_Data/02_Village_polygon_field_v2.csv", encoding="cp932", dtype=str)
key = pd.read_csv(f"{R}/02_kyudaka_v2.01/01_Data/03_KEY_AID.csv", dtype=str)
va = pd.read_csv(f"{R}/02_kyudaka_v2.01/02_Appendix/04_RekihakuRecord_VID_AID.csv", encoding="cp932", dtype=str)
br = pd.read_csv(f"{R}/03_src/01_org/02_Base_Record_diff_v2.csv", encoding="cp932", dtype=str)

print("points", len(pt), "unique VID", pt.VID.nunique())
print("polygon units", len(pg), "unique AID", pg.AID.nunique())
print("KEY rows", len(key), "unique KEY", key.KEY.nunique(), "unique AID", key.AID.nunique())
print("VID->AID rows", len(va), "VID with AID", va.AID.notna().sum())
print("\n相給 (holders per village) distribution:\n", pt["相給"].value_counts().sort_index())
print("\n村数 (villages per polygon) distribution:\n", pg["村数"].astype(int).clip(upper=10).value_counts().sort_index())
hcols = [c for c in pt.columns if c.startswith("領分")]
long = pt.melt(id_vars=["VID"], value_vars=hcols, value_name="holder").dropna(subset=["holder"])
print("\nholding rows", len(long), "distinct holder strings", long.holder.nunique())
print(long.holder.value_counts().head(25))
print("\nprovinces", pt["国ID"].nunique(), sorted(pt["国ID"].unique())[:3], "...")
print("lon/lat range", pt.Longitude.astype(float).agg(["min","max"]).tolist(), pt.Latitude.astype(float).agg(["min","max"]).tolist())
print("zero coords", (pt.Longitude.astype(float)==0).sum())
print("\nBase record rows", len(br))
k = br["旧　高（2）"]
print("kokudaka non-null", k.notna().sum(), "| rekihaku-linked (番号.1 notna)", br["番号.1"].notna().sum())
print(br[k.notna()].head(3).to_string())
print("polygon AIDs without KEY:", len(set(pg.AID) - set(key.AID)), "| KEY AIDs not in polygon file:", len(set(key.AID) - set(pg.AID)))

"""Independent location check: does a modern GSI place name matching the village name lie near Honda's point?

For each village: modern municipality = MAFF CITY_NAME of the settlements in its polygon unit; query the GSI
address search (https://msearch.gsi.go.jp/address-search/AddressSearch) for the village-name stem, keep hits
inside those municipalities' prefecture, report distance from Honda's point to the nearest hit.
Usage: 09_geocheck.py <sample.csv with VID> <out.csv> [cache.json]
"""
import glob, json, math, os, re, sys, time, urllib.parse
import pandas as pd, pyogrio, requests
from pathlib import Path

samp_csv, out = sys.argv[1:3]; cache_f = sys.argv[3] if len(sys.argv) > 3 else "data/interim/gsi_search_cache.json"
R = "data/raw/honda_kyudaka/repo/02_kyudaka_v2.01"
pt = pd.read_csv(f"{R}/01_Data/01_Village_point_data_v2.csv", encoding="cp932", dtype=str)
va = pd.read_csv(f"{R}/02_Appendix/04_RekihakuRecord_VID_AID.csv", encoding="cp932", dtype=str)
key = pd.read_csv(f"{R}/01_Data/03_KEY_AID.csv", dtype=str)
maff = pd.concat([pyogrio.read_dataframe(f, read_geometry=False, columns=["KEY", "PREF_NAME", "CITY_NAME"])
                  for f in glob.glob("data/interim/maff_extract/*/*/rcom.shp")])
city = key.merge(maff, on="KEY").groupby("AID").agg(pref=("PREF_NAME", "first"), cities=("CITY_NAME", lambda s: sorted(set(s))))
cache = json.load(open(cache_f)) if os.path.exists(cache_f) else {}

def search(q):
    if q not in cache:
        for attempt in range(5):
            try:
                r = requests.get("https://msearch.gsi.go.jp/address-search/AddressSearch?q=" + urllib.parse.quote(q), timeout=30)
                break
            except requests.exceptions.ConnectionError:
                time.sleep(5 * 2 ** attempt)
        else:
            raise
        cache[q] = r.json() if r.ok else []; time.sleep(0.4)
        if len(cache) % 50 == 0: Path(cache_f).write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return cache[q]
def stem(name):
    n = re.sub(r"[（(〔].*?[）)〕]", "", name)
    return re.sub(r"(村|町|新田|宿|郷)$", "", n) or n
def km(a, b):
    dx = (a[0] - b[0]) * 111.32 * math.cos(math.radians(a[1])); dy = (a[1] - b[1]) * 110.57
    return math.hypot(dx, dy)

s = pd.read_csv(samp_csv, dtype=str)[["VID"]].drop_duplicates().merge(pt, on="VID").merge(va[["VID", "AID"]], on="VID", how="left")
rows = []
for _, r in s.iterrows():
    c = city.loc[r.AID] if r.AID in city.index else None
    p = (float(r.Longitude), float(r.Latitude)); st = stem(r.村名)
    variants = list(dict.fromkeys([st, st.replace("ヶ", "が"), st.replace("ヶ", "ケ"), st.replace("ヶ", "")]))
    hits = []
    qs = ([f"{c.pref}{ct}{v}" for ct in c.cities for v in variants] if c is not None else []) + variants
    for q in qs:
        for f in search(q):
            t = f["properties"]["title"]; d = km(p, f["geometry"]["coordinates"])
            # GSI titles for 町丁目-level hits often omit the prefecture; accept those only when nearby
            if any(v in t for v in variants) and ((c is not None and c.pref in t) or d < 30):
                hits.append((d, t))
        if hits: break
    d, t = min(hits) if hits else (None, None)
    rows.append({"VID": r.VID, "国": r.国名, "郡": r.郡名, "村名": r.村名, "stem": st,
                 "modern_city": ",".join(c.cities) if c is not None else "", "gsi_hit": t, "dist_km": None if d is None else round(d, 2)})
Path(cache_f).write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
df = pd.DataFrame(rows); df.to_csv(out, index=False)
print(df.to_string())
ok = df.dist_km.notna()
print(f"\nmatched {ok.sum()}/{len(df)} | within 2 km: {(df.dist_km <= 2).sum()} | 2–5 km: {((df.dist_km > 2) & (df.dist_km <= 5)).sum()} | >5 km: {(df.dist_km > 5).sum()}")

"""Build holders table: Honda 領分 string -> CODH 藩ID (H###) or other-holder ID (O##), with holder_type.

Source of the mapping: `let ryobun = [...]` on each https://geoshape.ex.nii.ac.jp/av/han/<ID>/ page.
Also extracts CODH's per-village 石高 from those pages for cross-validation of our kokudaka join.
"""
import glob, json, os, re, sys
import pandas as pd
from lxml import html

av_dir, han_csv, holdings_csv, out_dir = sys.argv[1:5]
TYPE = {"O01": "shogunal", "O02": "imperial", "O03": "imperial", "O04": "court_noble", "O05": "religious",
        "O06": "hatamoto", "O07": "gosankyo", "O08": "gosankyo", "O17": "other", "O18": "unknown"}
rows, villages = [], []
for f in sorted(glob.glob(f"{av_dir}/han/*.html")):
    hid = os.path.basename(f)[:-5]
    s = open(f, encoding="utf-8").read()
    ryobun = json.loads(re.search(r"let ryobun = (\[.*?\]);", s).group(1))
    title = re.search(r"<title>\s*(.*?)(?: \[[HO]\d+\])? - ", s).group(1)
    htype = "domain" if hid.startswith("H") else TYPE.get(hid, "kotai_yoriai")  # O09–O16 are 交代寄合 houses etc.
    rows += [{"holder": r, "holder_id": hid, "codh_name": title, "holder_type": htype} for r in ryobun]
    for tr in html.fromstring(s).xpath("//table//tr[td]"):
        td = [c.text_content().strip() for c in tr.xpath("td")]
        villages.append({"holder_id": hid, "VID": td[1], "holder": td[6], "codh_koku": pd.to_numeric(td[7], errors="coerce")})
hm = pd.DataFrame(rows).drop_duplicates()
assert hm.holder.is_unique, hm[hm.holder.duplicated(keep=False)]
han = pd.read_csv(han_csv, dtype=str).rename(columns={"藩ID": "holder_id"})
hm = hm.merge(han[["holder_id", "藩名", "別名", "国・地域ID"]], on="holder_id", how="left")

hold = pd.read_csv(holdings_csv)
unmapped = sorted(set(hold.holder) - set(hm.holder))
print("holder strings:", hold.holder.nunique(), "| mapped:", hold.holder.isin(hm.holder).sum(), "/", len(hold), "| unmapped:", unmapped)
hold = hold.merge(hm[["holder", "holder_id", "holder_type"]], on="holder", how="left")
print(hold.groupby("holder_type").kokudaka.agg(["size", "sum"]).round().sort_values("sum", ascending=False).to_string())

cv = pd.DataFrame(villages).merge(hold, on=["VID", "holder"], how="left")
d = (cv.codh_koku - cv.kokudaka).abs()
print("\nCODH cross-check: rows", len(cv), "| matched", cv.kokudaka.notna().sum(), "| |diff|<=0.01:", (d <= 0.01).sum(), "| diff>0.01:", (d > 0.01).sum())
print(cv[d > 0.01].assign(diff=cv.codh_koku - cv.kokudaka).sort_values("diff", key=abs, ascending=False).head(8).to_string())
print("CODH total over listed rows:", round(cv.codh_koku.sum()), "| ours:", round(cv.kokudaka.sum()))
# Our zero where CODH has a value is the signature of a koku value lost in 02 (the 出雲 rows were found this way).
# CODH lower than ours is expected (it zeroes annotated texts and double-counts some sub-rows, NOTES §5).
lost = cv[(cv.kokudaka == 0) & (cv.codh_koku > 0)]
if len(lost):
    print(f"WARNING: {len(lost)} village×holder rows are 0 here but {round(lost.codh_koku.sum())} koku in CODH; check 02:")
    print(lost.groupby("holder").codh_koku.agg(["size", "sum"]).round().sort_values("sum", ascending=False).head(8).to_string())

hm.to_csv(f"{out_dir}/holders.csv", index=False)
hold.to_csv(holdings_csv, index=False)
cv.to_csv(f"{out_dir}/codh_kokudaka_crosscheck.csv", index=False)

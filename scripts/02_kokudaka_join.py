"""Restore per-(village, holder) kokudaka: Honda's Base_Record_diff_v2 joined to the Rekihaku 旧高旧領取調帳 paste.

Follows 03_src/02_src/01_JoinData_20240707.R (石高Flag==0 -> take Rekihaku value, else Honda's own),
with one deliberate deviation: Honda parses the text field 旧高（2）, which turns annotated values
(e.g. "２８１．７０６０・〔新田　５．４６８０〕") into 0. We use the numeric 旧高（1） instead (float32 in the
source, so rounded to 3 dp) and keep the original text in koku_text. Where the numeric column is 0 but the text is a
plain positive number, the text is used (see below).
"""
import sys, unicodedata
import pandas as pd

R, out = sys.argv[1], sys.argv[2]
br = pd.read_csv(f"{R}/03_src/01_org/02_Base_Record_diff_v2.csv", encoding="cp932", dtype=str)

# Sheet1 is a raw paste of Rekihaku search-result pages: header/pagination lines interleaved, NBSP padding.
rk = pd.read_excel(f"{R}/03_src/01_org/れきはくからのコピー形式.xlsx", sheet_name="Sheet1", header=None)
rk = rk.map(lambda v: v.replace("\xa0", " ").strip() if isinstance(v, str) else v)
rk.columns = ["reki_id", "reki_国", "reki_郡", "reki_村名", "reki_よみ", "reki_旧領名", "reki_旧県名", "koku1", "koku_text", "city1", "city2"]
rk = rk[pd.to_numeric(rk.reki_id, errors="coerce").notna()].copy()
rk["reki_id"] = rk.reki_id.astype(int)
assert rk.reki_id.is_unique and len(rk) == 97359, len(rk)
rk["koku1"] = pd.to_numeric(rk.koku1, errors="coerce").round(3)
# A few rows have 0 in the numeric column but a plain number in the text (41 in 出雲, mostly 松江藩: ~27,300 koku).
# Take the text there. Negative texts (美濃, deductions) and annotated ones (無高〔高…〕, 不記・…カ) stay 0.
text_num = pd.to_numeric(rk.koku_text.map(lambda s: unicodedata.normalize("NFKC", s).strip() if isinstance(s, str) else s),
                         errors="coerce").round(3)
from_text = rk.koku1.fillna(0).eq(0) & text_num.gt(0)
rk.loc[from_text, "koku1"] = text_num[from_text]
print("numeric koku 0 but text a positive number (text used):", from_text.sum(), "| koku", round(text_num[from_text].sum()),
      "|", rk.loc[from_text, "reki_国"].value_counts().to_dict())

br["reki_id"] = pd.to_numeric(br["番号.1"], errors="coerce").astype("Int64")
m = br.merge(rk, on="reki_id", how="left", validate="m:1")
_bad = m.reki_id.notna() & m.koku_text.isna() & m.koku1.isna()
assert not _bad.any(), m.loc[_bad, ["UID", "reki_id"]].head()
own = pd.to_numeric(m["旧　高（2）"], errors="coerce")
m["kokudaka"] = m.koku1.where(m["石高Flag"] == "0", own).fillna(0.0)
m["koku_source"] = m["石高Flag"].map({"0": "rekihaku", "1": "honda"})
m["村名"] = m.reki_村名.where(m["村名Flag"] == "0", m["旧村名"])
print("records", len(m), "| total kokudaka:", round(m.kokudaka.sum()), "| zero-koku records:", (m.kokudaka == 0).sum())
print("zero-koku text samples:", m.loc[m.kokudaka == 0, "koku_text"].value_counts().head(6).to_dict())

m.rename(columns={"UID": "VID", "旧領名（統合）": "holder"})[
    ["VID", "国ID", "郡ID", "国郡", "村名", "holder", "reki_旧領名", "reki_id", "kokudaka", "koku_text", "koku_source", "備考"]
].to_csv(out.replace(".csv", "_records.csv"), index=False)
hold = (m.groupby(["UID", "旧領名（統合）"], as_index=False)
          .agg(kokudaka=("kokudaka", "sum"), n_records=("kokudaka", "size"))
          .rename(columns={"UID": "VID", "旧領名（統合）": "holder"}))
print("holdings (village x holder):", len(hold), "| villages:", hold.VID.nunique())
print(hold.groupby("holder").kokudaka.sum().sort_values(ascending=False).head(12).round().to_string())
hold.to_csv(out, index=False)

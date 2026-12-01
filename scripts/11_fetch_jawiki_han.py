"""Map each CODH 藩ID to its jawiki article (from the link on codh.rois.ac.jp/han/<ID>/, saved in
data/raw/codh_han_pages/) and fetch the raw wikitext, 1 req/s.

Titles with a #fragment (branch domains described inside the parent article) fetch the parent article.
TITLE_FIX corrects CODH links that point at the wrong article; each correction says why.
Usage: 11_fetch_jawiki_han.py <articles_out_dir>   (writes data/interim/han_jawiki_titles.csv)
"""
import glob, os, re, sys, time, urllib.parse
import pandas as pd, requests
from pathlib import Path

TITLE_FIX = {
    "H092": ("伊勢崎藩", "CODH links 篠塚藩, a different (extinct) domain; 伊勢崎 = 伊勢崎藩"),
}
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
rows = []
for f in sorted(glob.glob("data/raw/codh_han_pages/H*.html")):
    hid = os.path.basename(f)[:-5]
    m = re.findall(r'https://ja\.wikipedia\.org/wiki/([^"<> ]+)', open(f, encoding="utf-8").read())
    title = urllib.parse.unquote(m[0]) if m else ""
    fix = TITLE_FIX.get(hid)
    rows.append({"holder_id": hid, "jawiki_title": fix[0] if fix else title, "codh_title": title, "title_fix": fix[1] if fix else ""})
t = pd.DataFrame(rows); t.to_csv("data/interim/han_jawiki_titles.csv", index=False)

s = requests.Session(); s.headers["User-Agent"] = "tokugawa-map research (personal)"
fail = []
for base in sorted(set(t.jawiki_title.str.split("#").str[0])):
    f = f"{out}/{base}.wiki"
    if os.path.exists(f) and os.path.getsize(f): continue
    r = s.get("https://ja.wikipedia.org/w/index.php?action=raw&title=" + urllib.parse.quote(base), timeout=30)
    if r.ok: Path(f).write_text(r.text, encoding="utf-8")
    else: fail.append((base, r.status_code))
    time.sleep(1)
print("titles:", len(t), "| corrected:", (t.title_fix != "").sum(), "| articles:", len(os.listdir(out)), "| failed:", fail)

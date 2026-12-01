"""Fetch jawiki 郡 articles (raw wikitext) and show the 知行 context for each spot-check village.
Usage: 10_wiki_gun_check.py <out_dir>  (village→article map is inline below)"""
import os, re, sys, time, urllib.parse, requests
from pathlib import Path
out = sys.argv[1]
CHECK = [("真名畑", "東白川郡"), ("岩熊", "城崎郡"), ("生桑", "速見郡"), ("寺庄", "甲賀郡"), ("竜ヶ岡", "明石郡"),
         ("上三林", "邑楽郡"), ("上小泉", "邑楽郡"), ("大西", "大原郡 (島根県)"), ("浮柳", "能美郡"), ("北目新田", "飽海郡"),
         ("田畑", "上伊那郡"), ("上古川", "西津軽郡"), ("菅池", "石川郡 (石川県)"), ("源助", "榛原郡"), ("大塩", "山辺郡"),
         ("菅原", "羽咋郡"), ("南小川", "下益城郡"), ("貴平", "豊田郡 (静岡県)"), ("笛倉", "夷隅郡"), ("小坂", "東筑摩郡")]
s = requests.Session(); s.headers["User-Agent"] = "tokugawa-map research spot-check (personal)"
for vil, art in CHECK:
    f = f"{out}/{art}.wiki"
    if not os.path.exists(f):
        r = s.get("https://ja.wikipedia.org/w/index.php?action=raw&title=" + urllib.parse.quote(art), timeout=30); time.sleep(1)
        Path(f).write_text(r.text if r.ok else "", encoding="utf-8")
    t = Path(f).read_text(encoding="utf-8")
    # 知行 sections are usually bullet lists: "* 幕府領 ... 村, 村, ..." or "* [[xx藩]] ... 村"
    sec = t[t.find("知行"):] if "知行" in t else ""
    hits = [ln.strip() for ln in sec.splitlines() if vil in ln][:3]
    print(f"\n## {vil} [{art}] article={'yes' if t else 'MISSING'} 知行section={'yes' if sec else 'no'}")
    for h in hits:
        i = h.find(vil); print("   …", re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", h[max(0, i - 160): i + 60]))

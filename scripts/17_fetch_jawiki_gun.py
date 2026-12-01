"""Fetch the jawiki article for every district (郡) in the dataset: source of district readings (lead sentence) and of the
「幕末の知行」 tables used for the national holder check (18_gun_check.py).

Matching: try the bare title (e.g. 夷隅郡); accept it when its breadcrumb or first sentence names the district's province
(陸奥/出羽 also accepted for the Meiji provinces 陸前・陸中・磐城・岩代・羽前・羽後). Otherwise follow the links on the
disambiguation page, then fall back to a title search. Pages are fetched 50 at a time through the MediaWiki API,
about 1 request per second.
Writes data/raw/jawiki_gun_all/<郡ID>.wiki and data/interim/gun_jawiki_titles.csv (郡ID, 郡名, 国名, title, method).
Usage: 17_fetch_jawiki_gun.py
"""
import json, os, re, time
import pandas as pd, requests
from pathlib import Path

OUT = "data/raw/jawiki_gun_all"; os.makedirs(OUT, exist_ok=True)
API = "https://ja.wikipedia.org/w/api.php"
S = requests.Session(); S.headers["User-Agent"] = "tokugawa-map research (personal; jdetmer04 on GitHub)"
# Source spellings that differ from the article title (old or variant characters)
ALIAS = {"奄藝郡": "奄芸郡", "西々条郡": "西西条郡", "詫麻郡": "託麻郡", "巌手郡": "岩手郡", "見島郡": "見島郡"}
OLD = {"陸前": "陸奥", "陸中": "陸奥", "磐城": "陸奥", "岩代": "陸奥", "羽前": "出羽", "羽後": "出羽"}

def get(params):
    for i in range(6):
        try:
            r = S.get(API, params={"format": "json", "formatversion": 2, **params}, timeout=60); time.sleep(1)
            if r.ok: return r.json()
            print("API status", r.status_code, "- retrying")
        except requests.RequestException as e: print("API error", e, "- retrying")
        time.sleep(10 * (i + 1))
    print("API gave up:", params.get("titles") or params.get("srsearch")); return {}

CACHE = "data/interim/jawiki_gun_cache.json"   # title -> wikitext, so reruns don't refetch
cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
def fetch(titles):
    """title -> wikitext ('' if missing), following redirects; 50 per request."""
    todo = [t for t in dict.fromkeys(titles) if t not in cache]
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        j = get({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": 1, "titles": "|".join(chunk)})
        q = j.get("query", {}); red = {r["from"]: r["to"] for r in q.get("redirects", []) + q.get("normalized", [])}
        got = {p["title"]: (p["revisions"][0]["slots"]["main"]["content"] if "revisions" in p else "") for p in q.get("pages", [])}
        if not q: continue                                                  # failed request: leave uncached
        for t in chunk:
            u = t
            while u in red: u = red[u]
            cache[t] = got.get(u, "")
        Path(CACHE).write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return [cache.get(t, "") for t in titles]

def names_province(text, prov):
    # Province must be in the breadcrumb (Pathnav) or the first sentence. A looser "anywhere near the top" test
    # matched 常陸's 行方郡 to the Fukushima 行方郡, whose article mentions 常陸国 in passing.
    nav = " ".join(re.findall(r"\{\{Pathnav[^}]*\}\}", text[:3000]))
    lead = next((ln for ln in text.splitlines() if ln.startswith("'''")), "")[:300]
    head = nav + " " + lead
    return f"{prov}国" in head or (prov in OLD and f"{OLD[prov]}国" in head)
def is_disamb(text): return bool(re.search(r"\{\{\s*(aimai|Aimai|曖昧さ回避|地名の曖昧さ回避)", text))

v = pd.read_csv("data/processed/villages.csv", usecols=["郡ID", "郡名", "国名"]).drop_duplicates("郡ID")
v = v[v.郡名.notna()]
v["q"] = v.郡名.map(lambda x: ALIAS.get(x, x))                                  # name used to look up the article
rows = {}
fetch(sorted(set(v.q)))
for r in v.itertuples():                                                    # 1. bare title
    t = cache.get(r.q, "")
    if t and not is_disamb(t) and names_province(t, r.国名): rows[r.郡ID] = (r.q, t, "title")
cand = {}                                                                     # 2. disambiguation links
for r in v.itertuples():
    if r.郡ID in rows: continue
    t = cache.get(r.q, "")
    links = re.findall(r"\[\[(" + re.escape(r.q) + r"[^\]|#]*)", t) if t else []
    links += [f"{r.q} ({r.国名}国)", f"{r.q} ({OLD.get(r.国名, r.国名)}国)"]
    cand[r.郡ID] = list(dict.fromkeys(links))
fetch([c for cs in cand.values() for c in cs])
for r in v.itertuples():
    for c in cand.get(r.郡ID, []):
        t = cache.get(c, "")
        if t and not is_disamb(t) and names_province(t, r.国名): rows[r.郡ID] = (c, t, "disambiguation"); break
for r in v.itertuples():                                                    # 3. search
    if r.郡ID in rows: continue
    j = get({"action": "query", "list": "search", "srlimit": 5, "srsearch": f'intitle:{r.q} {OLD.get(r.国名, r.国名)}国'})
    hits = [h["title"] for h in j.get("query", {}).get("search", []) if h["title"].startswith(r.q[:-1])]
    for c, t in zip(hits, fetch(hits)):
        if t and not is_disamb(t) and names_province(t, r.国名): rows[r.郡ID] = (c, t, "search"); break

out = []
for r in v.itertuples():
    title, text, how = rows.get(r.郡ID, ("", "", "not_found"))
    if text: Path(f"{OUT}/{r.郡ID}.wiki").write_text(text, encoding="utf-8")
    out.append({"郡ID": r.郡ID, "郡名": r.郡名, "国名": r.国名, "title": title, "method": how})
out = pd.DataFrame(out); out.to_csv("data/interim/gun_jawiki_titles.csv", index=False)
print(out.method.value_counts().to_string()); print(out[out.method == "not_found"].to_string())

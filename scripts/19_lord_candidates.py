"""Evidence for "who was lord on 慶応4年1月1日 (25 Jan 1868)" for domains whose lord_1868 is still blank.

For each such domain: take the last three lords linked in the 歴代藩主 section of its jawiki article (the article CODH
links, data/raw/jawiki_han/articles), fetch those lords' own articles (MediaWiki API, 50 per request, ~1 req/s), and keep
only sentences that date a succession, retirement or death in 1858–1871. A reader (subagent) then decides the incumbent
from that evidence, quoting it; nothing is decided here.
Writes data/interim/lord_evidence.jsonl (one domain per line) and caches articles in data/raw/jawiki_lords/.
Usage: 19_lord_candidates.py
"""
import json, os, re, time
import pandas as pd, requests
from pathlib import Path

API = "https://ja.wikipedia.org/w/api.php"
S = requests.Session(); S.headers["User-Agent"] = "tokugawa-map research (personal; jdetmer04 on GitHub)"
RAW = "data/raw/jawiki_lords"; os.makedirs(RAW, exist_ok=True)
CACHE = f"{RAW}/cache.json"
cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}

def fetch(titles):
    todo = [t for t in dict.fromkeys(titles) if t not in cache]
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        for k in range(6):
            r = S.get(API, params={"format": "json", "formatversion": 2, "action": "query", "prop": "revisions", "rvprop": "content",
                                   "rvslots": "main", "redirects": 1, "titles": "|".join(chunk)}, timeout=60); time.sleep(1)
            if r.ok: break
            print("API status", r.status_code, "- retrying"); time.sleep(10 * (k + 1))
        else: continue
        q = r.json().get("query", {}); red = {x["from"]: x["to"] for x in q.get("redirects", []) + q.get("normalized", [])}
        got = {p["title"]: (p["revisions"][0]["slots"]["main"]["content"] if "revisions" in p else "") for p in q.get("pages", [])}
        for t in chunk:
            u = t
            while u in red: u = red[u]
            cache[t] = got.get(u, "")
        Path(CACHE).write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return {t: cache.get(t, "") for t in titles}

def section(text, name):
    m = re.search(r"^(=+)\s*" + re.escape(name) + r"\s*\1\s*$", text, re.M)
    if not m: return None
    rest = text[m.end():]; nxt = re.search(rf"^={{1,{len(m.group(1))}}}[^=]", rest, re.M)
    return rest[: nxt.start()] if nxt else rest

YEARS = r"(安政[5-7五六七]|万延|文久|元治|慶応|明治[元1-4一二三四]|18[56]\d|187[01])"
KEY = r"(家督|藩主|隠居|相続|襲封|跡を継|死去|没|就任|継い|養子|廃藩|知藩事|版籍奉還)"
def evidence(text):
    text = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text)
    sents = re.split(r"(?<=。)|\n", text)
    hits = [s.strip() for s in sents if re.search(YEARS, s) and re.search(KEY, s) and len(s.strip()) < 300]
    return list(dict.fromkeys(hits))[:12]

E = pd.read_csv("data/processed/holder_entities.csv")
D = E[(E.holder_type == "domain") & E.lord_1868.isna()]
titles = pd.read_csv("data/interim/han_jawiki_titles.csv").set_index("holder_id").jawiki_title
per = {}
for r in D.itertuples():
    base, _, frag = titles[r.entity_id].partition("#")
    text = open(f"data/raw/jawiki_han/articles/{base}.wiki", encoding="utf-8").read()
    scope = (section(text, frag) or text) if frag else text
    sec = section(scope, "歴代藩主") or (scope if frag else "")
    links = [m.group(1) for ln in sec.splitlines() if ln.lstrip().startswith(("#", "|", "*"))
             for m in [re.search(r"\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]", ln)] if m and not re.match(r"(File|ファイル|画像|Image):", m.group(1))]
    links = [l for l in links if not re.search(r"(藩|家|国|位|守|大夫|頭|年)$", l)]
    per[r.entity_id] = (r, links[-3:])
arts = fetch([l for _, ls in per.values() for l in ls])
with open("data/interim/lord_evidence.jsonl", "w", encoding="utf-8") as f:
    for eid, (r, ls) in per.items():
        f.write(json.dumps({"id": eid, "domain": r.name, "house": r.house if isinstance(r.house, str) else "",
                            "last_lords_listed": r.last_lords if isinstance(r.last_lords, str) else "",
                            "candidates": [{"article": l, "found": bool(arts.get(l)), "evidence": evidence(arts.get(l, ""))} for l in ls]},
                           ensure_ascii=False) + "\n")
n_ev = sum(1 for _, ls in per.values() for l in ls if evidence(arts.get(l, "")))
print("domains:", len(per), "| candidate articles:", sum(len(ls) for _, ls in per.values()), "| with dated evidence:", n_ev)

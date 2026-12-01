"""Castle holders: final ruling house, status (譜代/外様/親藩) and official kokudaka (表高) per domain,
parsed from the 歴代藩主 section of the jawiki article CODH links each 藩ID to.

The section is a series of house blocks:  === 松平（奥平）家 === / "10万石、譜代" / "# [[lord]]（reading）〔rank〕" ...
The LAST block is taken as the house holding the domain at the end of the Edo period. Lord lists carry no dates,
so last_lords gives the final two listed lords; the 1868-01-01 incumbent is one of them (often the
penultimate when a succession happened in 1868–71). Domains whose article has no parseable block are left
blank and listed for manual entry rather than guessed.
Usage: 13_han_lords.py <articles_dir> <out.csv>
"""
import re, sys
import pandas as pd

art_dir, out = sys.argv[1:3]
titles = pd.read_csv("data/interim/han_jawiki_titles.csv")
STATUS = {"譜代": "fudai", "外様": "tozama", "親藩": "shinpan", "家門": "shinpan", "御三家": "shinpan"}
link = lambda s: re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)

def koku(text):
    """Last kokudaka in a '5万石→6万石→…' string, in koku."""
    vals = re.findall(r"(?:(\d+(?:\.\d+)?)万)?(?:(\d+)千)?(?:(\d+)百)?(\d+)?余?石", text.replace(",", ""))
    vals = [v for v in vals if any(v)]
    if not vals: return None
    m, k, h, r = vals[-1]
    return float(m or 0) * 1e4 + int(k or 0) * 1e3 + int(h or 0) * 100 + int(r or 0)

def section(text, heading):
    """Body under the first heading whose title contains `heading`, up to the next heading of the same or higher level."""
    m = re.search(rf"^(=+)\s*[^=\n]*{re.escape(heading)}[^=\n]*\s*\1\s*$", text, re.M)
    if not m: return None
    lvl = len(m.group(1)); rest = text[m.end():]
    nxt = re.search(rf"^={{1,{lvl}}}[^=]", rest, re.M)
    return rest[: nxt.start()] if nxt else rest

MARK = re.compile(r"^(?:=+\s*(?P<h>[^=\n]+?)\s*=+|;\s*(?P<d>[^\n]+)|\*\s*(?P<b>[^\s\-－–—:：]*家[^\s\-－–—]*)\s*[-－–—:：]?(?P<brest>.*))\s*$", re.M)
SKIP_LINK = re.compile(r"^(File|ファイル|画像|Image):|^\d+年$|^#")
def lords_in(body):
    out = [link(re.match(r"#+\s*(.*)", l).group(1)) for l in body.splitlines() if l.startswith("#")]
    if not out:  # wikitable: first non-file link of each row
        for row in re.split(r"^\|-.*$", body, flags=re.M)[1:]:
            links = [x for x in re.findall(r"\[\[([^\]|]+)(?:\|([^\]]*))?\]\]", row) if not SKIP_LINK.match(x[0])]
            if links: out.append(links[0][1] or links[0][0])
    return [re.split(r"[（(〔<]", x)[0].strip() for x in out if x]
BRACKETS = re.compile(r"(\s*[（(〔［\[][^）)〕］\]]{0,12}[）)〕］\]])+$")
VALID_HOUSE = re.compile(r"^[^→。、\s]{1,14}(家|氏)$")
def parse_houses(sec):
    marks = list(MARK.finditer(sec))
    if not marks:
        lords = lords_in(sec)
        info = next((link(l) for l in sec.splitlines() if l.strip() and not l.startswith(("#", "{", "|", "!", "<"))), "")
        return [("", info, lords)] if lords else []
    houses = []
    for i, m in enumerate(marks):
        body = sec[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(sec)]
        name = link(m.group("h") or m.group("d") or m.group("b") or "").strip("'")
        lines = [l.strip() for l in body.splitlines() if l.strip()]
        head = [l for l in lines if not l.startswith(("#", "{", "|", "!", "<", "※"))][:4]
        info = link((m.group("brest") or "") + " " + name + " " + " ".join(head)).replace("'", "")
        lords = lords_in(body)
        if lords and VALID_HOUSE.search(BRACKETS.sub("", name)) and not re.search(r"宮家|知事", name + " ".join(head)): houses.append((name, info, lords))
    return houses

rows = []
for _, t in titles.iterrows():
    base, _, frag = t.jawiki_title.partition("#")
    try: text = open(f"{art_dir}/{base}.wiki", encoding="utf-8").read()
    except FileNotFoundError: rows.append({"holder_id": t.holder_id, "jawiki": t.jawiki_title, "parse": "no_article"}); continue
    scope = section(text, frag) if frag else text
    sec = section(scope or "", "歴代藩主") if scope else None
    if sec is None and frag and scope: sec = scope          # branch-domain sections often list lords directly
    houses = parse_houses(sec or "")
    if not houses:
        rows.append({"holder_id": t.holder_id, "jawiki": t.jawiki_title, "parse": "needs_review"}); continue
    house, info, lords = houses[-1]
    st = next((v for k, v in STATUS.items() if k in info), None)
    rows.append({"holder_id": t.holder_id, "jawiki": t.jawiki_title, "parse": "ok" if st else "needs_review", "house": house,
                 "status": st, "omotedaka": koku(info), "status_line": info[:80],
                 "last_lords": " / ".join(lords[-2:]), "n_houses": len(houses)})
df = pd.DataFrame(rows)

# Independent check: lord surname in Rekihaku 旧領名 strings such as "片桐石見守（小泉藩）領分" (c. 1869).
h = (pd.read_csv("data/interim/holdings_v2_records.csv", usecols=["holder", "reki_旧領名"])
       .merge(pd.read_csv("data/interim/holders.csv")[["holder", "holder_id"]], on="holder")
       .rename(columns={"holder_id": "codh_holder_id"}))
lord = h.reki_旧領名.str.extract(r"^([^（(・]+)（")[0]
lord = lord.where(~lord.fillna("").str.contains(r"(藩|領|領分|預所|県|提封)$|^[^\u4e00-\u9fff]"))  # domain names, not lords
reki = (h.assign(lord=lord).dropna(subset=["lord"]).groupby("codh_holder_id").lord
          .agg(lambda s: s.value_counts().index[0]).rename("reki_lord"))
df = df.merge(reki, left_on="holder_id", right_index=True, how="left")
def surnames(house):
    if not isinstance(house, str): return []
    core = BRACKETS.sub("", house).rstrip("家氏")
    return [x for x in re.split(r"[（）()〔〕・]", core) if x] + re.findall(r"[（(〔]([^）)〕]+)[）)〕]", house)
df["reki_check"] = [None if not isinstance(r, str) else ("match" if any(r.startswith(x) or r.startswith(x[-2:]) for x in surnames(hs)) else "MISMATCH")
                    for hs, r in zip(df.house, df.reki_lord)]
df.loc[df.reki_check == "MISMATCH", "parse"] = "needs_review"
# 表高 sanity vs. the 1869 Rekihaku total we computed (actual yields usually exceed 表高, rarely by >2x or under 0.4x)
calc = pd.read_csv("data/interim/holdings_v2.csv").groupby("holder_id").kokudaka.sum()
df["koku_ratio"] = (calc.reindex(df.holder_id).values / df.omotedaka).round(2)
df.loc[(df.koku_ratio < 0.4) | (df.koku_ratio > 2.0), "parse"] = "needs_review"
han = pd.read_csv("data/raw/codh_han/han-20250919.csv").rename(columns={"藩ID": "holder_id"})
df = han[["holder_id", "藩名"]].merge(df, on="holder_id", how="right")
# Manual review (data/interim/han_lords_reviewed.csv): values read from the same jawiki articles, with the
# evidence quoted per row. Overrides the automatic parse for those domains.
import os
rv_f = "data/interim/han_lords_reviewed.csv"
if os.path.exists(rv_f):
    rv = pd.read_csv(rv_f).set_index("holder_id")
    df = df.set_index("holder_id")
    for c in ["house", "status", "omotedaka"]:
        df.loc[rv.index, c] = rv[c]
    df["lord_1868"] = rv.lord_1868.reindex(df.index)
    df["review_note"] = rv.review_note.reindex(df.index)
    df["evidence"] = rv.evidence.reindex(df.index)
    full = rv.status.notna() & rv.omotedaka.notna()
    df.loc[rv.index[full], "parse"] = "reviewed"
    df.loc[rv.index[~full], "parse"] = "reviewed_partial"
    df = df.reset_index()
df.to_csv(out, index=False)
print(df.parse.value_counts().to_dict(), "| status found:", df.status.notna().sum(), "| omotedaka found:", df.omotedaka.notna().sum())
print(df[df.parse == "ok"].sample(10, random_state=1)[["holder_id", "藩名", "house", "status", "omotedaka", "last_lords"]].to_string())
print("rekihaku check:", df.reki_check.value_counts().to_dict())
print(df[df.reki_check == "MISMATCH"][["holder_id", "藩名", "house", "reki_lord"]].to_string())
print("not parsed:", df[df.parse != "ok"][["holder_id", "藩名", "jawiki", "parse"]].to_string())

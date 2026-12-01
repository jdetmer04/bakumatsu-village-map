"""National holder check: our holdings vs the 「幕末の知行」 tables in jawiki district articles (17_fetch_jawiki_gun.py).

The tables are compiled from the same 旧高旧領取調帳, so this checks our processing (village join, holder resolution,
domain identification), not the register itself. Each table row is a holder group ("幕府領・旗本領", "[[久留里藩]]") with
the villages it held; "●" marks a village containing temple/shrine land.

Per matched village we compare holder classes: shogunal, hatamoto, religious, gosankyo, imperial/court, kotai_yoriai,
and each domain by name. Office lands (役知), stipend lands (給知) and other labels are not classified and not compared.
Writes data/interim/gun_check_villages.csv (one row per matched village) and data/interim/gun_check_provinces.csv.
Usage: 18_gun_check.py
"""
import re
import pandas as pd

def unlink(s):
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.split(r"<ref|\{\{efn|<br", s)[0]                         # footnote or note text cut off by the row split
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    return re.sub(r"\{\{[^}]*\}\}|'{2,3}", "", s)

# Table name -> our (CODH) name for the same domain, and domains created after Keiō 4/1/1 (25 Jan 1868) -> what held the land on that
# date in our data ("|" = alternatives). The tables use names from the early Meiji years; on these our Keiō 4/1/1 data
# is the right one.
SAME = {"津": "安濃津", "加賀": "金沢", "尾張": "名古屋", "尼崎": "尼ヶ崎", "龍野": "竜野", "豊橋": "吉田", "下館": "下舘",
        "平": "磐城平", "西大路": "仁正寺", "紀州": "和歌山", "紀伊": "和歌山", "久保田": "秋田", "鶴岡": "庄内",
        "竜岡": "田野口", "龍岡": "田野口", "野村": "大垣新田"}
SAME_IN = {("武蔵", "金沢"): "六浦"}                                # 武蔵金沢藩 (米倉家) is CODH's 六浦, not Kaga
LATER = {"田辺": "D:田辺|D:和歌山", "新宮": "D:和歌山", "犬山": "D:名古屋", "今尾": "D:名古屋", "松岡": "D:水戸",
         "静岡": "hatamoto|shogunal", "矢島": "kotai_yoriai", "志筑": "kotai_yoriai", "堀江": "kotai_yoriai",
         "田原本": "kotai_yoriai", "吉見": "D:三上", "岩崎": "D:秋田", "岡山新田": "D:鴨方|D:生坂"}
ALTS = [set(v.split("|")) for v in LATER.values() if "|" in v]

PROVS = sorted(set(pd.read_csv("data/processed/villages.csv", usecols=["国名"]).国名) |
               {"陸奥", "出羽", "武州", "上州", "野州", "常州", "総州"}, key=len, reverse=True)
def domain_core(name):
    """'上総久留里藩' / '久留里藩' / '[[上総国|上総]]久留里藩' -> '久留里'"""
    n = unlink(name).replace("藩", "").strip()
    for p in PROVS:
        if n.startswith(p) and len(n) > len(p): n = n[len(p):]; break
    return re.sub(r"[（(].*?[）)]", "", n).strip()

def classify(token, prov=""):
    # Parenthetical notes describe administration, not the holder: 尾張藩(太田代官) is Owari land run by Owari's intendant
    t = re.sub(r"[（(].*?[）)]", "", unlink(token)).strip()
    if re.search(r"幕府|天領|代官|預|郡代", t): return "shogunal"      # 龍野預地 = shogunal land entrusted to Tatsuno
    if "藩" in t:
        core = domain_core(t)
        if not core or core == "領": return None                  # category cell 「藩領」
        return LATER.get(core) or "D:" + SAME_IN.get((prov, core), SAME.get(core, core))
    if "旗本" in t: return "hatamoto"
    if re.search(r"一橋|田安|清水", t): return "gosankyo"
    if re.search(r"交代寄合", t): return "kotai_yoriai"
    if re.search(r"皇室|禁裏|宮家|公家|仙洞|女院", t): return "imperial"
    if re.search(r"寺|社|神宮|院|門跡|山", t): return "religious"
    return None                                                  # 役知, 給知, etc.: not compared

def tables(text):
    """Yield (label, village list) rows from wikitables whose header mentions 知行 and 村名."""
    for tb in re.findall(r"\{\|.*?\n\|\}", text, flags=re.S):
        if "知行" not in tb or "村名" not in tb: continue
        for row in re.split(r"\n\|-[^\n]*", tb)[1:]:
            cells = []
            for ln in row.strip().splitlines():
                if not ln.startswith("|") or ln.startswith("|}"): continue
                for c in ln[1:].split("||"):
                    c = re.sub(r"^\s*(rowspan|colspan|style)[^|]*\|", "", c).strip()
                    cells.append(c)
            k = next((i for i, c in enumerate(cells) if re.fullmatch(r"\d+(村|町|ヶ村|か村)?", unlink(c).strip())), None)
            if k is None or k == 0 or k + 1 >= len(cells): continue
            yield cells[k - 1], cells[k + 1]

def norm(v): return re.sub(r"[（(].*?[）)]|●|◎|○|\s", "", unlink(v)) if isinstance(v, str) else ""

V = pd.read_csv("data/processed/villages.csv", usecols=["VID", "国名", "郡ID", "村名"])
H = pd.read_csv("data/processed/holdings.csv")
E = pd.read_csv("data/processed/holder_entities.csv").set_index("entity_id")
TYPE = {"shogunal": "shogunal", "hatamoto": "hatamoto", "religious": "religious", "gosankyo": "gosankyo",
        "imperial": "imperial", "court_noble": "imperial", "kotai_yoriai": "kotai_yoriai"}
H_by = dict(tuple(H.groupby("VID")))
def ours(vid):
    h = H_by.get(vid)
    fief = set(); rel_any = False
    if h is None: return fief, rel_any
    for r in h.itertuples():
        if r.holder_type == "religious": rel_any = True
        if r.tenure == "exempt": continue
        if r.holder_type == "domain": fief.add("D:" + domain_core(str(E.name.get(r.entity_id, r.holder_name))))
        elif r.holder_type in TYPE: fief.add(TYPE[r.holder_type])
    return fief, rel_any

G = pd.read_csv("data/interim/gun_jawiki_titles.csv")
rows = []
for g in G[G.title.notna()].itertuples():
    try: text = open(f"data/raw/jawiki_gun_all/{g.郡ID}.wiki", encoding="utf-8").read()
    except FileNotFoundError: continue
    vil = V[V.郡ID == g.郡ID]
    byname = vil.groupby(vil.村名.map(norm)).VID.apply(list).to_dict()
    wiki = {}; ambiguous = set()                                 # VID -> (classes, unclassified labels, marked ●)
    for label, vlist in tables(text):
        cls = {x for t in re.split(r"・|、|と", label) for x in (classify(t, g.国名) or "").split("|") if x}
        uncl = [t for t in re.split(r"・|、|と", unlink(label)) if t.strip() and classify(t, g.国名) is None]
        for raw in re.split(r"、|，|,", vlist):
            n = norm(raw)
            if not n or n not in byname: continue
            if len(byname[n]) > 1: ambiguous.update(byname[n]); continue   # same name twice in the district: can't tell which
            for vid in byname[n]:
                c, u, dot = wiki.get(vid, (set(), [], False))
                wiki[vid] = (c | cls, u + uncl, dot or "●" in raw)
    for vid, (wcls, uncl, dot) in ((k, x) for k, x in wiki.items() if k not in ambiguous):
        ocls, orel = ours(vid)
        if "hatamoto" in wcls and "kotai_yoriai" in ocls: ocls = (ocls - {"kotai_yoriai"}) | {"hatamoto"}   # kōtai-yoriai were hatamoto by rank
        comparable = wcls - {"religious"}, ocls - {"religious"}
        missing, extra = comparable[0] - comparable[1], comparable[1] - comparable[0]
        for a in ALTS:                                           # one of the alternatives present in ours is enough
            if a & comparable[1] and a & missing: missing -= a
        if any(a >= missing | (a & comparable[1]) for a in ALTS) and not missing: extra -= set().union(*ALTS)
        status = "agree" if not missing and not extra else \
                 "ours_extra" if not missing else "missing_in_ours" if not extra else "conflict"
        if uncl and status == "ours_extra": status = "agree_with_unclassified"   # e.g. 役知 holders we classify differently
        rows.append({"VID": vid, "郡ID": g.郡ID, "国名": g.国名, "status": status,
                     "wiki": "|".join(sorted(wcls)), "ours": "|".join(sorted(ocls)), "unclassified": "|".join(sorted(set(uncl))),
                     "religious_mark": dot, "ours_religious": orel})
R = pd.DataFrame(rows)
R.to_csv("data/interim/gun_check_villages.csv", index=False)
P = R.groupby("国名").status.value_counts().unstack(fill_value=0)
P["n"] = P.sum(axis=1)
P["agree_pct"] = (100 * P.get("agree", 0) / P.n).round(1)
P = P.join(R.groupby("国名").apply(lambda d: round(100 * (d.religious_mark == d.ours_religious).mean(), 1)).rename("religious_mark_agree_pct"))
P.sort_values("agree_pct").to_csv("data/interim/gun_check_provinces.csv")
print("villages matched:", len(R), "of", len(V), "| districts with tables:", R.郡ID.nunique())
print(R.status.value_counts().to_string())
print("religious ● vs ours (any religious record) agree:", round(100 * (R.religious_mark == R.ours_religious).mean(), 1), "%")
print(P.sort_values("agree_pct").head(12).to_string())

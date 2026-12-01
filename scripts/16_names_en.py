"""English (Hepburn) names for everything the map shows, each with the method that produced it.

Writes data/processed/names_en.csv: kind, key, ja, en, short, method
  kind     province | district | domain | house | lord | category | name (any other holder or administrator string)
  key      what to look the row up by: entity_id for domains, the Japanese string otherwise
  en       display form ("Oshi Domain", "Matsudaira (Okudaira)", "Saitō Jizaemon")
  short    short form for map labels (domains: "Oshi"); else = en
  method   source_kana  romaji from a kana reading given in the source (jawiki lead for domains)
           manual       hand-written standard reading (scripts/names_en_manual.json)
           llm          reading by a language model (Sonnet) from the kanji, with confidence high/medium/low, from
                        data/interim/names_llm_out_*.csv (Musashi names so far). Better than pykakasi for temple names
                        (Sino-Japanese readings) and Edo-period given names, but still unverified: shown with ≈
           machine      pykakasi reading of kanji, with a few suffix rules. Personal and temple names have several
                        possible readings, so treat these as approximate; the page marks them with ≈
Columns: + confidence (llm rows only).
Usage: 16_names_en.py   (after 11 and 12)
"""
import json, re
import pandas as pd, pykakasi

M = json.load(open("scripts/names_en_manual.json", encoding="utf-8"))
kks = pykakasi.kakasi()
def mac(r): return r.replace("ou", "ō").replace("oo", "ō").replace("uu", "ū").replace("aa", "ā")
def cap(r): return r[:1].upper() + r[1:]
def kana_romaji(kana):
    """Hepburn with macrons, except across the -ura (浦) ending: とようら is Toyoura, not Toyōra."""
    if kana.endswith("うら") and len(kana) > 2: return kana_romaji(kana[:-2]) + "ura"
    return mac("".join(x["hepburn"] for x in kks.convert(kana))).replace("'", "")
rows = []
def add(kind, key, ja, en, method, short=None): rows.append({"kind": kind, "key": key, "ja": ja, "en": en, "short": short or en, "method": method})

for ja, en in M["provinces"].items(): add("province", ja, ja, en, "manual")
# Districts are keyed by 郡ID: one name can be read differently in different provinces (海部郡: Ama in Owari, Kaifu in Awa).
# Hand-written readings (Musashi, Edo-period forms such as 新座 Niikura) win; elsewhere the kana reading in the lead of
# the district's jawiki article (17_fetch_jawiki_gun.py), which usually gives the modern reading.
G = pd.read_csv("data/interim/gun_jawiki_titles.csv")
for g in G.itertuples():
    if g.国名 == "武蔵" and g.郡名 in M["districts"]:
        add("district", g.郡ID, g.郡名, M["districts"][g.郡名], "manual"); continue
    if g.郡ID in M["districts_by_id"]:
        add("district", g.郡ID, g.郡名, M["districts_by_id"][g.郡ID], "manual"); continue
    try: text = open(f"data/raw/jawiki_gun_all/{g.郡ID}.wiki", encoding="utf-8").read()
    except FileNotFoundError: continue
    kana_pat = r"'''\s*[（(]([ぁ-んゔー・、 　]+?)(?:[，,；;）)]|$)"
    m = re.search("'''" + re.escape(g.郡名) + kana_pat, text) or re.search("'''[^']+" + kana_pat, text)   # own name first
    if not m: continue
    kana = re.split(r"[・、]", re.sub(r"[ 　]", "", m.group(1)))[0]                                   # first of several readings
    kana = re.sub(r"(ぐん|のこおり|こおり|ごおり)$", "", kana)                                           # incl. archaic 〜のこおり
    add("district", g.郡ID, g.郡名, cap(kana_romaji(kana)), "source_kana")
for ja, en in M["houses"].items(): add("house", ja, ja, en, "manual")
for ja, en in M["lords"].items(): add("lord", ja, ja, en, "manual")
# Lords on 慶応4年1月1日: readings given with the evidence-based decisions (19 + subagents), and for the lords already known
# (lord_review.csv first: its readings correct the decisions). Some batches dropped macrons; long surnames get them back.
import glob as _g
SURNAME_MAC = {"Soma": "Sōma", "Naito": "Naitō", "Okubo": "Ōkubo", "Ozeki": "Ōzeki", "Otawara": "Ōtawara", "Kano": "Kanō",
               "Okochi": "Ōkōchi", "Ooka": "Ōoka", "Todo": "Tōdō", "Yagyu": "Yagyū", "Hojo": "Hōjō", "Rokugo": "Rokugō",
               "Shinjo": "Shinjō", "Honjo": "Honjō", "Toyama": "Tōyama", "Ota": "Ōta", "Endo": "Endō", "Kato": "Katō",
               "Ito": "Itō", "Mori": "Mori", "Goto": "Gotō", "Omura": "Ōmura", "Ando": "Andō", "So": "Sō"}
def fix_mac(en): s, _, g = en.partition(" "); return f"{SURNAME_MAC.get(s, s)} {g}".strip()
lords_seen = set(M["lords"])
for f in _g.glob("data/interim/lord_review.csv") + sorted(_g.glob("data/interim/lord_decisions_*.csv")) + _g.glob("data/interim/lord_known_en.csv"):
    for r in pd.read_csv(f, dtype=str).dropna(subset=["lord_1868", "lord_en"]).itertuples():
        if r.lord_1868 not in lords_seen: lords_seen.add(r.lord_1868); add("lord", r.lord_1868, r.lord_1868, fix_mac(r.lord_en), "llm")
for ja, en in M["categories"].items(): add("category", ja, ja, en, "manual")

# ---- domains: reading from the lead of the jawiki article CODH links ('''X藩'''（xはん）) ----------------------------------
titles = pd.read_csv("data/interim/han_jawiki_titles.csv")
han = pd.read_csv("data/raw/codh_han/han-20250919.csv").set_index("藩ID")
ents = pd.read_csv("data/processed/holder_entities.csv")
dname = ents[ents.holder_type == "domain"].set_index("entity_id").name
prov_of = {ja: en for ja, en in M["provinces"].items()}
for t in titles.itertuples():
    base, _, frag = t.jawiki_title.partition("#")
    text = open(f"data/raw/jawiki_han/articles/{base}.wiki", encoding="utf-8").read()
    m = re.search("'''" + re.escape(frag or base) + r"'''\s*[（(]([ぁ-んゔー・ 　]+?)(?:[、，,；;）)]|$)", text)
    if m:
        kana = re.sub(r"\s*はん$", "", m.group(1).strip())
        short, method = cap(mac("".join(x["hepburn"] for x in kks.convert(kana.replace("・", "")))).replace("'", "")), "source_kana"
    else:
        short, method = M["domains"][t.holder_id], "manual"
    if t.holder_id in M["domains"]: short, method = M["domains"][t.holder_id], "manual"
    ja = dname.get(t.holder_id, "")
    prov = next((en for pj, en in prov_of.items() if ja.startswith(pj)), "")
    q = re.search(r"[（(](.+?)[）)]", han.loc[t.holder_id, "藩名"]) if t.holder_id in han.index else None
    pre = prov.lower().replace("ō", "o").replace("ū", "u")       # leads such as ひたちししど fuse the province into the name
    if pre and short.lower().replace("ō", "o").replace("ū", "u").startswith(pre) and len(short) > len(prov) + 2:
        short = cap(short[len(prov):]); q = q or True
    en = f"{short} Domain" + (f" ({prov})" if q else "")
    add("domain", t.holder_id, dname.get(t.holder_id, han.loc[t.holder_id, "藩名"]), en, method, short)

# ---- everything else: machine reading ------------------------------------------------------------------------------------
GLOSS = [("支配所", " intendancy"), ("支配", " intendancy"), ("預所", " (entrusted)"), ("預地", " (entrusted)"), ("奉行", " magistrate"),
         ("給地", " stipend land"), ("除地", ""), ("無高", ""), ("知行所", ""), ("知行", ""), ("領分", ""), ("領", "")]
TOKEN = {"左衛門": "zaemon", "右衛門": "emon", "兵衛": "bei", "衛門": "emon", "次郎": "jirō", "太郎": "tarō", "三郎": "saburō"}
SUFFIX = {"寺": "-ji", "院": "-in", "庵": "-an", "坊": "-bō", "堂": "-dō", "社": " Shrine", "神社": " Shrine", "宮": " Shrine",
          "明神": " Myōjin", "権現": " Gongen", "山": "-san"}
def read(s, person):
    toks = kks.convert(s)
    out = []
    for i, x in enumerate(toks):
        o, h = x["orig"], x["hepburn"]
        if i == len(toks) - 1 and o in SUFFIX and out: out[-1] += SUFFIX[o]; continue
        tail = next((k for k in TOKEN if o.endswith(k)), None)       # 次左衛門 → ji + zaemon, not tsugi-zaemon
        if tail and o != tail:
            head = o[: -len(tail)]
            h = ("ji" if head == "次" else "".join(y["hepburn"] for y in kks.convert(head))) + TOKEN[tail]
        out.append(mac(TOKEN.get(o, h)))
    if person and len(out) > 1: return cap(out[0]) + " " + cap("".join(out[1:]))
    return " ".join(cap(w) for w in "".join(out).split(" ")) if not person else cap("".join(out))
INST = [("神社", " Shrine"), ("大神", " Shrine"), ("明神", " Myōjin"), ("権現", " Gongen"), ("八幡", " Hachiman"), ("天神", " Tenjin"),
        ("寺", "-ji"), ("院", "-in"), ("庵", "-an"), ("坊", "-bō"), ("堂", "-dō"), ("社", " Shrine"), ("宮", " Shrine")]
def machine(s, person):
    parts = []
    for p in re.split(r"[／/・]", re.sub(r"[《》]", "", s)):
        p = re.split(r"[　\s＊〔(（]", p)[0].replace("〓", "?")
        gl = ""
        while True:                                          # 除地無高 etc.: strip every trailing tenure word
            k = next((k for k, _ in GLOSS + [("高", "")] if p.endswith(k) and len(p) > len(k)), None)
            if not k: break
            gl = gl or dict(GLOSS + [("高", "")])[k]; p = p[: -len(k)]
        suf = next(((k, v) for k, v in INST if p.endswith(k) and len(p) > len(k)), None) if not person else None
        if suf: parts.append(read(p[: -len(suf[0])], False) + suf[1] + gl)
        elif p: parts.append(read(p, person) + gl)
    return " / ".join(parts)

H = pd.read_csv("data/processed/holdings.csv")
seen = {r["key"] for r in rows}
kinds = dict(zip(ents.entity_id, ents.holder_type))
cand = pd.concat([H[["holder_name", "holder_type"]].rename(columns={"holder_name": "s"}),
                  ents[["name", "holder_type"]].rename(columns={"name": "s"}),
                  H[["administered_by_text"]].rename(columns={"administered_by_text": "s"}).assign(holder_type="admin")]).dropna().drop_duplicates("s")
for r in cand.itertuples():
    if r.s in seen or r.holder_type == "domain": continue
    seen.add(r.s)
    if r.s in prov_of or r.s in M["districts"]: continue
    add("name", r.s, r.s, machine(r.s, person=r.holder_type == "hatamoto"), "machine")
import glob
llm = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(glob.glob("data/interim/names_llm_out_*.csv"))]) if glob.glob("data/interim/names_llm_out_*.csv") else None
out = pd.DataFrame(rows)
if llm is not None:
    llm = llm.dropna(subset=["ja", "en"]).drop_duplicates("ja").set_index("ja")
    hit = (out.kind == "name") & out.key.isin(llm.index)
    out.loc[hit, "en"] = out.loc[hit, "key"].map(llm.en); out.loc[hit, "short"] = out.loc[hit, "en"]
    out.loc[hit, "method"] = "llm"; out.loc[hit, "confidence"] = out.loc[hit, "key"].map(llm.confidence)
out.to_csv("data/processed/names_en.csv", index=False)
print(out.groupby(["kind", "method"]).size().to_string())

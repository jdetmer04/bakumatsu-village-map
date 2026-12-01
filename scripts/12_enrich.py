"""Enrich holdings into a proper data model (gameplan §3), undoing Honda's category collapse.

Outputs (data/processed/):
  holdings.csv        one row per Rekihaku record (village x holder entity), with tenure and kokudaka
  holder_entities.csv one row per individual holder: domains (H###), shogunate (O01), each hatamoto (HT####),
                      each religious institution per province (RL#####), other O-codes
  villages.csv        one row per village: names, kana reading, romaji, point, totals, effective holder count

Tenure:
  fief      ordinary holding (領分 / 知行 / 寺社領 / 朱印地)
  exempt    除地: tax-exempt plot inside a village (mostly shrines/temples, often 無高). Not a lordship, so it is
            NOT counted as a holder when deciding whether a village is split (相給).
  entrusted 預所/預地: shogunal land administered by a domain; administered_by names that domain.
Romaji: modified Hepburn generated from Honda's kana reading (よみ), never from kanji. Long vowels ou/oo/uu are
macronised automatically, so names across morpheme boundaries (e.g. お+うち) can be wrong. Flagged romaji_auto: 1 auto, 2 reading marked uncertain (?) by Honda, 0 no reading.
"""
import re
import pandas as pd
import pykakasi

I, R, P = "data/interim", "data/raw", "data/processed"
rec = pd.read_csv(f"{I}/holdings_v2_records.csv", dtype={"reki_id": "Int64"})
hold = pd.read_csv(f"{I}/holders.csv")
han = pd.read_csv(f"{R}/codh_han/han-20250919.csv", dtype=str)
va = pd.read_csv(f"{R}/honda_kyudaka/repo/02_kyudaka_v2.01/02_Appendix/04_RekihakuRecord_VID_AID.csv", encoding="cp932", dtype=str)
pt = pd.read_csv(f"{R}/honda_kyudaka/repo/02_kyudaka_v2.01/01_Data/01_Village_point_data_v2.csv", encoding="cp932", dtype=str)

rec = rec.merge(hold[["holder", "holder_id", "holder_type"]], on="holder", how="left").merge(va[["VID", "AID"]], on="VID", how="left")
name = rec.reki_旧領名.fillna("").str.strip()

# ---- tenure ------------------------------------------------------------------------------------------------
rec["tenure"] = "fief"
rec.loc[name.str.contains("除地"), "tenure"] = "exempt"
m = name.str.extract(r"^(.+?)(?:藩)?(?:御)?預(?:所|処|地|り所)")[0]
ent = rec.holder_type.eq("shogunal") & m.notna()
rec.loc[ent, "tenure"] = "entrusted"
han_by_name = han.groupby("藩名").藩ID.agg(list)
def resolve_han(n):
    n = re.sub(r"^(.*（)?(.+?)(）)?$", r"\2", str(n)).replace("藩", "")
    ids = han_by_name.get(n, [])
    return ids[0] if len(ids) == 1 else None
rec["administered_by_text"] = m.where(ent)
rec["administered_by"] = rec.administered_by_text.map(lambda x: resolve_han(x) if isinstance(x, str) else None)

# ---- holder entities -----------------------------------------------------------------------------------------
def norm(n):
    n = re.sub(r"^(代官|郡代)・", "", n)
    return re.sub(r"(知行所|知行|領分|采地|役収|領)$", "", n).strip() or n
rec["holder_name"] = name.map(norm)
key = rec.holder_id.copy()  # domains + O-codes keep CODH IDs
ht = rec.holder_type.eq("hatamoto") & name.ne("")
rl = rec.holder_type.eq("religious") & name.ne("")
key[ht] = "HT:" + rec.holder_name[ht]
key[rl] = "RL:" + rec.国ID[rl] + ":" + rec.holder_name[rl]
rec["entity_key"] = key
ent_ids = {}
for prefix, width in [("HT:", 4), ("RL:", 5)]:
    ks = sorted(k for k in key.unique() if k.startswith(prefix))
    ent_ids.update({k: f"{prefix[:2]}{i + 1:0{width}d}" for i, k in enumerate(ks)})
rec["entity_id"] = rec.entity_key.map(lambda k: ent_ids.get(k, k))

ents = (rec.groupby("entity_id")
           .agg(name=("holder_name", lambda s: s.mode().iat[0] if s.ne("").any() else ""),
                holder_type=("holder_type", "first"), codh_holder_id=("holder_id", "first"),
                honda_holder=("holder", "first"), n_villages=("VID", "nunique"), kokudaka=("kokudaka", "sum"),
                provinces=("国ID", lambda s: ",".join(sorted(set(s)))))
           .reset_index())
ents.loc[ents.entity_id.str.match(r"^[HO]\d"), "name"] = ents.honda_holder
lords = pd.read_csv(f"{I}/han_lords.csv")[["holder_id", "house", "status", "omotedaka", "lord_1868", "last_lords", "jawiki", "parse", "review_note"]]
ents = ents.merge(lords.rename(columns={"holder_id": "entity_id", "parse": "lord_parse"}), on="entity_id", how="left")
# Lord on 慶応4年1月1日 where the domain article gives no date: decided from dated sentences in the lords' own articles
# (19_lord_candidates.py -> subagent decisions with quoted evidence, data/interim/lord_decisions_*.csv).
import glob, os
dec = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(glob.glob(f"{I}/lord_decisions_*.csv"))]) if glob.glob(f"{I}/lord_decisions_*.csv") else None
ents["lord_source"] = ents.lord_1868.notna().map({True: "reviewed", False: ""})
if dec is not None:
    dec = dec[dec.lord_1868.notna() & (dec.confidence != "none")].set_index("id")
    fill = ents.entity_id.isin(dec.index) & ents.lord_1868.isna()
    ents.loc[fill, "lord_1868"] = ents.loc[fill, "entity_id"].map(dec.lord_1868)
    ents.loc[fill, "lord_source"] = "lord_articles:" + ents.loc[fill, "entity_id"].map(dec.confidence)
    ents.loc[fill, "lord_evidence"] = ents.loc[fill, "entity_id"].map(dec.evidence)
# Reviewer corrections and gap fills (data/interim/lord_review.csv) win over the decisions, never over hand-reviewed rows
if os.path.exists(f"{I}/lord_review.csv"):
    rv = pd.read_csv(f"{I}/lord_review.csv", dtype=str).set_index("id")
    fix = ents.entity_id.isin(rv.index) & (ents.lord_source != "reviewed")
    ents.loc[fix, "lord_1868"] = ents.loc[fix, "entity_id"].map(rv.lord_1868)
    ents.loc[fix, "lord_source"] = "review:" + ents.loc[fix, "entity_id"].map(rv.confidence)
    ents.loc[fix, "lord_evidence"] = ents.loc[fix, "entity_id"].map(rv.note)
ents["generic_name"] = ents.entity_id.str.startswith("RL") & ents.name.str.fullmatch(r"(社|寺|寺社|社寺|宮)(領|除地)?|.*?除地無高")

# ---- villages ---------------------------------------------------------------------------------------------------
kks = pykakasi.kakasi()
def romaji(kana):
    if not isinstance(kana, str) or not kana: return ""
    parts = []
    for p in re.split(r"[・／/]", kana):
        r = "".join(x["hepburn"] for x in kks.convert(p))
        r = r.replace("ou", "ō").replace("oo", "ō").replace("uu", "ū")
        parts.append(r[:1].upper() + r[1:])
    return " · ".join(parts)
eff = rec[rec.tenure != "exempt"]
vill = pt[["VID", "国ID", "国名", "郡ID", "郡名", "村名", "よみ", "Longitude", "Latitude"]].merge(va[["VID", "AID"]], on="VID", how="left")
vill["romaji"] = vill.よみ.str.replace("?", "", regex=False).map(romaji)
vill["romaji_auto"] = 1                                                    # 1 = generated from kana
vill.loc[vill.よみ.fillna("").str.contains(r"\?"), "romaji_auto"] = 2       # 2 = Honda marked the reading uncertain
vill.loc[vill.よみ.isna(), "romaji_auto"] = 0                               # 0 = no reading available
vill = vill.merge(rec.groupby("VID").kokudaka.sum().rename("koku_total"), on="VID", how="left")
vill = vill.merge(eff.groupby("VID").entity_id.nunique().rename("n_holders"), on="VID", how="left")
vill = vill.merge(rec[rec.tenure == "exempt"].groupby("VID").size().rename("n_exempt_plots"), on="VID", how="left")
vill[["n_holders", "n_exempt_plots"]] = vill[["n_holders", "n_exempt_plots"]].fillna(0).astype(int)

cols = ["VID", "AID", "国ID", "郡ID", "村名", "entity_id", "holder_name", "holder_type", "holder", "holder_id", "reki_旧領名",
        "tenure", "administered_by", "administered_by_text", "kokudaka", "koku_text", "koku_source", "reki_id"]
rec[cols].rename(columns={"holder": "honda_holder", "holder_id": "codh_holder_id"}).to_csv(f"{P}/holdings.csv", index=False)
ents.to_csv(f"{P}/holder_entities.csv", index=False)
vill.to_csv(f"{P}/villages.csv", index=False)

print("tenure:", rec.tenure.value_counts().to_dict())
print("entrusted koku by administering domain (top):", rec[rec.tenure == "entrusted"].groupby("administered_by_text").kokudaka.sum().sort_values(ascending=False).head(6).round().to_dict(),
      "| unresolved to H-id:", rec[(rec.tenure == "entrusted") & rec.administered_by.isna()].administered_by_text.unique()[:10])
print("entities by type:", ents.holder_type.value_counts().to_dict(), "| generic religious names:", ents.generic_name.sum())
print("villages: n_holders dist", vill.n_holders.clip(upper=5).value_counts().sort_index().to_dict(), "| Honda 相給>1:", (pt.相給.astype(int) > 1).sum(), "| ours >1:", (vill.n_holders > 1).sum())
print(vill[["村名", "よみ", "romaji"]].sample(8, random_state=4).to_string())
print(ents[ents.holder_type == "hatamoto"].sort_values("kokudaka", ascending=False).head(5)[["entity_id", "name", "n_villages", "kokudaka", "provinces"]].to_string())

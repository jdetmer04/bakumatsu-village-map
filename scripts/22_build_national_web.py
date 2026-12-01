"""National web export (the national counterpart of 14_build_web.py).

Outputs into <out_dir>:
  japan.pmtiles     MVT, gzip, cut with tippecanoe (one run per layer, merged with tile-join). Layers and zooms:
                      lowland 4–8 (DEM land), land 9–13 (MAFF settlements), outside 9–13 (land not in the register),
                      blocks 4–9 (largest holder, dissolved), villages 10–13, vlabels 11–13 (village label points),
                      provinces 4–13, meiji 6–13, districts 7–13, dlabels 7–13
                    Village fields: aid, f/h (fill and hatch colour), t (legend class), k (largest holder), hs ("|id|id|":
                    every fief holder, so the page can highlight any holder with one style expression), nm, rm, nh,
                    koku (all records, tax-exempt plots included)
  relief.pmtiles    from 21_relief.py (not written here)
  details/K##.json  per province (国ID = first 3 characters of the AID): villages, readings, every holding record
  entities.json     every holder entity (house, status, 表高, lord, English name, bbox of its land) + English names
  search.json       [aid, kanji, kana, romaji, 郡ID, lon, lat] per village
  meta.json         legend classes, castles, province/Meiji/city label points, district English names
  fonts/            Noto Sans glyph PBFs (Latin ranges) for map labels; kanji/kana are drawn with the viewer's own fonts
Usage: 22_build_national_web.py <japan.gpkg> <out_dir>
"""
import json, os, shutil, subprocess, sys, tempfile, time
import geopandas as gpd, pandas as pd, requests
from shapely.geometry import mapping
from pathlib import Path

gpkg, out = sys.argv[1:3]
os.makedirs(f"{out}/details", exist_ok=True)
T = time.time()
def log(*a): print(f"[{time.time() - T:5.0f}s]", *a, flush=True)
L = {n: gpd.read_file(gpkg, layer=n) for n in ["villages", "blocks", "land", "lowland", "outside", "provinces", "meiji", "districts", "castles"]}
E = pd.read_csv("data/processed/holder_entities.csv").set_index("entity_id")
NAMES = pd.read_csv("data/processed/names_en.csv")
log("layers read")

# ---- colours ------------------------------------------------------------------------------------------------------------
# Domains: a hue family by status, a shade within it chosen so that touching domains of the same family never share one
# (greedy graph colouring, most-connected first). Everything else: one fixed colour per holder type.
FAM = {"tozama": ["#c8a46e", "#b39a62", "#d3b47f", "#a8905f", "#c9b483", "#b8895a", "#dcc292", "#9f9868", "#bf9f78", "#a9a273"],
       "fudai": ["#8fb0c9", "#7fa6b8", "#a2bdd3", "#86b8ad", "#76a0a8", "#9ab6c6", "#6f97b3", "#a7c4c0", "#8aa3c4", "#7cb0a0"],
       "shinpan": ["#e0b45c", "#d39f4f", "#e8c672", "#c99760", "#dcbf80", "#cfa748"],
       "dom_other": ["#c8bba0", "#b9ad94", "#d4c8ad", "#aea58f"]}
TYPES = [("shogunal", "#a996bf", "Shogunal land (bakuryō)", "幕領"), ("hatamoto", "#e2a998", "Hatamoto fiefs", "旗本知行"),
         ("religious", "#a9c09a", "Temple & shrine land", "寺社領"), ("gosankyo", "#e6cf8f", "Tokugawa branch houses", "御三卿領"),
         ("kotai_yoriai", "#d9a3b4", "Kōtai-yoriai houses", "交代寄合"), ("imperial", "#ecdc84", "Imperial & court land", "皇室・公家領"),
         ("other", "#bdb6a6", "Other / unknown", "その他・不明")]
TYPE_CLS = {"court_noble": "imperial", "unknown": "other"}
FIXED = {k: c for k, c, _, _ in TYPES}
blocks = L["blocks"]
dom = blocks[blocks.type1 == "domain"].copy()
dom["fam"] = dom.key1.map(lambda k: E.status.get(k) if E.status.get(k) in ("tozama", "fudai", "shinpan") else "dom_other")
g = dom.dissolve(by="key1", aggfunc="first").reset_index()
g["geometry"] = g.geometry.buffer(2000)                                 # "touching" = within 2 km (exclaves, coast gaps)
pairs = gpd.sjoin(g[["key1", "fam", "geometry"]], g[["key1", "fam", "geometry"]], predicate="intersects")
pairs = pairs[(pairs.key1_left != pairs.key1_right) & (pairs.fam_left == pairs.fam_right)]
nbr = pairs.groupby("key1_left").key1_right.agg(set).to_dict()
FAMOF = g.set_index("key1").fam.to_dict()
shade = {}
for k in sorted(g.key1, key=lambda k: -len(nbr.get(k, ()))):
    pal = FAM[FAMOF[k]]
    used = {shade[n] for n in nbr.get(k, ()) if n in shade}
    free = [c for c in pal if c not in used]
    # fall back to the least-used neighbour colour if a family runs out (logged)
    shade[k] = free[0] if free else min(pal, key=lambda c: sum(shade.get(n) == c for n in nbr.get(k, ())))
    if not free: print("  colour clash unavoidable for", k)
def colour(key, htype):
    if htype == "domain": return shade.get(key, FAM["dom_other"][0]), FAMOF.get(key, "dom_other")
    c = TYPE_CLS.get(htype, htype) if isinstance(htype, str) else "other"
    return FIXED.get(c, FIXED["other"]), (c if c in FIXED else "other")
log("domains coloured:", len(shade), "| max same-family neighbours:", max((len(x) for x in nbr.values()), default=0))
SPLIT_MIN = 0.15
classes = [{"id": "tozama", "color": FAM["tozama"][0], "swatch": FAM["tozama"][:4], "en": "Domains: tozama", "ja": "外様藩"},
           {"id": "fudai", "color": FAM["fudai"][0], "swatch": FAM["fudai"][:4], "en": "Domains: fudai", "ja": "譜代藩"},
           {"id": "shinpan", "color": FAM["shinpan"][0], "swatch": FAM["shinpan"][:4], "en": "Domains: shinpan", "ja": "親藩"},
           {"id": "dom_other", "color": FAM["dom_other"][0], "swatch": FAM["dom_other"][:3], "en": "Domains: status unrecorded", "ja": "藩（区分不明）"}] + \
          [{"id": k, "color": c, "en": en, "ja": ja} for k, c, en, ja in TYPES]

# ---- tile tables ----------------------------------------------------------------------------------------------------------
v = L["villages"]
fc = [colour(k, t) for k, t in zip(v.key1, v.type1)]
v["f"] = [c for c, _ in fc]; v["t"] = [t for _, t in fc]
v["h"] = [colour(k, t)[0] if isinstance(k, str) and s >= SPLIT_MIN else "" for k, t, s in zip(v.key2, v.type2, v.share2.fillna(0))]
v["k"] = v.key1.fillna(""); v["hs"] = v.hs.fillna("")
v["nm"] = v.村名.fillna("")
VC = pd.read_csv("data/processed/villages.csv")
v["rm"] = v.AID.map(VC.dropna(subset=["romaji"]).groupby("AID").romaji.agg(" · ".join)).fillna("")
# Village koku includes tax-exempt plots (除地), as the click panel and the national total do; 20's koku_total and
# shares count fief land only, which is what the largest-holder colouring needs.
KALL = pd.read_csv("data/processed/holdings.csv", usecols=["AID", "kokudaka"]).groupby("AID").kokudaka.sum()
v["koku"] = v.AID.map(KALL).fillna(0).round().astype(int); v["nh"] = v.n_holders.fillna(0).astype(int)
villages = v[["AID", "f", "h", "t", "k", "hs", "nm", "rm", "koku", "nh", "geometry"]].rename(columns={"AID": "aid"})
vlabels = villages[["aid", "nm", "rm", "koku", "geometry"]].copy(); vlabels["geometry"] = v.geometry.representative_point()
bf = [colour(k, t) for k, t in zip(blocks.key1, blocks.type1)]
blocks = blocks.assign(f=[c for c, _ in bf], t=[t for _, t in bf], k=blocks.key1)[["f", "t", "k", "geometry"]]
DIST_EN = NAMES[NAMES.kind == "district"].set_index("key").en
PROV_EN = NAMES[NAMES.kind == "province"].set_index("ja").en
dist = L["districts"].rename(columns={"郡ID": "id"})
dlabels = dist.copy(); dlabels["geometry"] = dist.geometry.representative_point()
dlabels["ja"] = dlabels.郡名; dlabels["en"] = dlabels.id.map(DIST_EN).fillna(""); dlabels = dlabels[["id", "ja", "en", "geometry"]]
SPEC = {"lowland": (L["lowland"][["geometry"]], 4, 8), "land": (L["land"][["kind", "geometry"]], 9, 13), "outside": (L["outside"][["geometry"]], 9, 13),
        "blocks": (blocks, 4, 9), "villages": (villages, 10, 13), "vlabels": (vlabels, 11, 13),
        "provinces": (L["provinces"].rename(columns={"prov": "p"})[["p", "geometry"]], 4, 13),
        "meiji": (L["meiji"].rename(columns={"国名": "p"})[["p", "geometry"]], 6, 13),
        "districts": (dist[["id", "geometry"]], 7, 13), "dlabels": (dlabels, 7, 13)}

tmp = tempfile.mkdtemp(prefix="jtiles_", dir=os.environ.get("TMPDIR"))
parts = []
for name, (gdf, z0, z1) in SPEC.items():
    f = f"{tmp}/{name}.geojsonl"
    with open(f, "w", encoding="utf-8") as fh:
        for rec, geom in zip(gdf.drop(columns="geometry").to_dict("records"), gdf.to_crs(4326).geometry):
            if geom is None or geom.is_empty: continue
            fh.write(json.dumps({"type": "Feature", "properties": {k: (None if pd.isna(x) else x.item() if hasattr(x, "item") else x) for k, x in rec.items()},
                                 "geometry": mapping(geom)}, ensure_ascii=False) + "\n")
    parts.append(f"{tmp}/{name}.pmtiles")
    pts = gdf.geom_type.iloc[0] == "Point"
    subprocess.run(["tippecanoe", "-o", parts[-1], "--force", "--quiet", "-P", f"-Z{z0}", f"-z{z1}", "-l", name,
                    "--no-feature-limit", "--no-tile-size-limit"] +
                   (["-r1"] if pts else ["--detect-shared-borders", "--no-tiny-polygon-reduction"]) + [f], check=True)
    log("tiled", name, round(os.path.getsize(parts[-1]) / 1e6, 1), "MB")
subprocess.run(["tile-join", "-o", f"{out}/japan.pmtiles", "--force", "--quiet", "--no-tile-size-limit",
                "-n", "Village holdings 1868", "-A", "CODH / Honda / Rekihaku / MAFF / GSI"] + parts, check=True)
shutil.rmtree(tmp)
log("japan.pmtiles", round(os.path.getsize(f"{out}/japan.pmtiles") / 1e6, 1), "MB")

# ---- details (per province), search ------------------------------------------------------------------------------------------
H = pd.read_csv("data/processed/holdings.csv")
cen = v.set_index("AID").geometry.representative_point().to_crs(4326)
# Largest first; ties broken by entity ID so rebuilds produce identical files
Hv = dict(tuple(H.sort_values(["kokudaka", "entity_id"], ascending=[False, True], kind="stable").groupby("VID")))
shards = {}
for aid, vg in VC.groupby("AID"):
    vs = []
    for r in vg.itertuples():
        hh = Hv.get(r.VID)
        vs.append({"n": r.村名 if isinstance(r.村名, str) else "", "y": r.よみ if isinstance(r.よみ, str) else "", "r": r.romaji if isinstance(r.romaji, str) else "",
                   "ra": int(r.romaji_auto), "k": round(float(r.koku_total) if pd.notna(r.koku_total) else 0.0, 3),
                   "h": [] if hh is None else [[x.entity_id, x.holder_name if isinstance(x.holder_name, str) and x.holder_name else x.honda_holder,
                         x.tenure, round(float(x.kokudaka), 3), x.administered_by_text if isinstance(x.administered_by_text, str) else ""]
                        for x in hh.itertuples()]})
    p = cen.get(aid)
    shards.setdefault(aid[:3], {})[aid] = {"g": vg.郡ID.iloc[0], "p": vg.国名.iloc[0], "c": [round(p.x, 5), round(p.y, 5)] if p is not None else None, "v": vs}
for k, d in shards.items():
    Path(f"{out}/details/{k}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
srch = [[r.AID, r.村名 if isinstance(r.村名, str) else "", r.よみ if isinstance(r.よみ, str) else "", r.romaji if isinstance(r.romaji, str) else "", r.郡ID,
         *([round(cen[r.AID].x, 4), round(cen[r.AID].y, 4)] if r.AID in cen.index else [None, None])]
        for r in VC.itertuples() if isinstance(r.AID, str)]                  # villages with no polygon can't be shown
Path(f"{out}/search.json").write_text(json.dumps(srch, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
log("details shards:", len(shards), "| search entries:", len(srch))

# ---- entities ----------------------------------------------------------------------------------------------------------------
MCODE = {"source_kana": "k", "manual": "h", "llm": "l", "machine": "a"}
by_key = {(r.kind, r.key): r for r in NAMES.itertuples()}
def en_of(kind, key):
    r = by_key.get((kind, key))
    return [r.en, MCODE[r.method]] if r is not None and isinstance(r.en, str) and r.en else None
# bbox of every holder's fief land, from unit points (for "show me all of it")
hv = H[H.tenure != "exempt"][["AID", "entity_id"]].drop_duplicates()
hv = hv.join(pd.DataFrame({"x": cen.x, "y": cen.y}), on="AID").dropna()
bb = hv.groupby("entity_id").agg(x0=("x", "min"), y0=("y", "min"), x1=("x", "max"), y1=("y", "max")).round(3)
ent = {}
for eid, r in E.iterrows():
    s = lambda x: x if isinstance(x, str) else ""
    ent[eid] = {"name": r["name"], "type": r.holder_type, "house": s(r.house), "status": s(r.status),
                "omotedaka": None if pd.isna(r.omotedaka) else float(r.omotedaka), "lord": s(r.lord_1868),
                "lord_src": s(r.lord_source), "nv": int(r.n_villages), "koku": round(float(r.kokudaka)),
                "generic": bool(r.generic_name) if not pd.isna(r.generic_name) else False,
                "en": en_of("domain", eid) or en_of("category", r["name"]) or en_of("name", r["name"]),
                "house_en": (en_of("house", r.house) or [""])[0] if isinstance(r.house, str) else "",
                "lord_en": (en_of("lord", r.lord_1868) or [""])[0] if isinstance(r.lord_1868, str) else "",
                "col": colour(eid, r.holder_type)[0],
                "bb": bb.loc[eid].tolist() if eid in bb.index else None}
used = set(H.holder_name.dropna()) | set(H.administered_by_text.dropna())
names_en = {k: e for k in sorted(used) if (e := en_of("name", k) or en_of("category", k))}
Path(f"{out}/entities.json").write_text(json.dumps({"entities": ent, "names_en": names_en}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
log("entities:", len(ent), "| MB", round(os.path.getsize(f"{out}/entities.json") / 1e6, 1))

# ---- meta ------------------------------------------------------------------------------------------------------------------------
DOM = NAMES[NAMES.kind == "domain"].set_index("key")
castles = []
for r in L["castles"].to_crs(4326).itertuples():
    e = ent[r.藩ID]
    castles.append({"id": r.藩ID, "ja": r.藩名, "en": DOM.short.get(r.藩ID, ""), "lon": round(r.geometry.x, 5), "lat": round(r.geometry.y, 5),
                    "house": e["house"], "house_en": e["house_en"], "status": e["status"], "omotedaka": e["omotedaka"], "koku": e["koku"]})
def lpts(gdf, col, en):
    p = gdf.copy(); p["geometry"] = p.geometry.representative_point(); p = p.to_crs(4326)
    area = gdf.area                                                    # label priority: larger provinces win overlaps
    return [{"ja": r[col], "en": en.get(r[col], ""), "lon": round(r.geometry.x, 4), "lat": round(r.geometry.y, 4), "a": round(area[i] / 1e6)}
            for i, r in p.iterrows()]
# Cities with no village cover (their cores are not in the register): positions of the castles / central districts
CITIES = [{"ja": "江戸", "en": "Edo", "lon": 139.7528, "lat": 35.6852, "rank": 1}, {"ja": "京", "en": "Kyōto", "lon": 135.7681, "lat": 35.0116, "rank": 1},
          {"ja": "大坂", "en": "Ōsaka", "lon": 135.5023, "lat": 34.6873, "rank": 1}]
REGIONS = [{"ja": "蝦夷地", "en": "Ezo", "note_en": "not in the register", "note_ja": "取調帳の対象外", "lon": 142.8, "lat": 43.4},
           {"ja": "琉球", "en": "Ryūkyū", "note_en": "not in the register", "note_ja": "取調帳の対象外", "lon": 127.9, "lat": 26.4}]
stats = {"villages": len(VC), "koku": round(float(VC.koku_total.sum())), "domains": int((E.holder_type == "domain").sum()),
         "hatamoto": int((E.holder_type == "hatamoto").sum())}
meta = {"bounds": [122.5, 23.5, 146.5, 46.0], "split_min": SPLIT_MIN, "stats": stats, "classes": classes, "castles": castles,
        "provinces": lpts(L["provinces"], "prov", PROV_EN), "meiji": lpts(L["meiji"], "国名", PROV_EN),
        "cities": CITIES, "regions": REGIONS,
        "districts_en": {k: x for k, x in DIST_EN.items() if isinstance(x, str)},
        "districts_ja": {k: x for k, x in zip(dist.id, dist.郡名) if isinstance(x, str)}}
Path(f"{out}/meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
log("castles:", len(castles))

# ---- glyphs: Noto Sans (OFL) PBFs for Latin, Latin Extended (macrons), punctuation, maths (≈) -----------------------------------
for font in ["Noto Sans Regular", "Noto Sans Medium", "Noto Sans Italic"]:
    os.makedirs(f"{out}/fonts/{font}", exist_ok=True)
    for rng in ["0-255", "256-511", "8192-8447", "8704-8959", "12288-12543"]:
        f = f"{out}/fonts/{font}/{rng}.pbf"
        if os.path.exists(f): continue
        r = requests.get(f"https://protomaps.github.io/basemaps-assets/fonts/{font}/{rng}.pbf", timeout=30)
        if r.ok: Path(f).write_bytes(r.content)
        else: print("  no glyphs for", font, rng, r.status_code)
    # Every other 256-character range gets an empty glyph file. MapLibre asks for the range of any character it does not
    # draw with local fonts (e.g. full-width （） in 周防山口藩（岩国領）), and a 404 made it drop the whole castle layer.
    for i in range(0, 65536, 256):
        f = f"{out}/fonts/{font}/{i}-{i + 255}.pbf"
        if not os.path.exists(f): open(f, "wb").close()
log("done")

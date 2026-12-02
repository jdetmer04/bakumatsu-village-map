# PROVENANCE

## Downloads (all 2026-11-12)

| Local path | Source | Licence / terms |
|---|---|---|
| `data/raw/honda_kyudaka/repo/` | `git clone --depth 1 https://github.com/yaoyue00085856/Kyudaka_agrivillage.git`, commit `2994dfeb0424d90bfda84c0da2a766070041f39c` (2026-06-08) | CC BY-SA 4.0. The embedded Rekihaku data (`03_src/01_org/*.xlsx`) is also subject to the 国立歴史民俗博物館 database terms (https://www.rekihaku.ac.jp/doc/db_kitei.pdf; read 2026-11-12, see "Rekihaku terms" below) |
| `data/raw/maff_shuraku_2015/MA0001_2015_2015_{01..47}.zip` | https://www.maff.go.jp/j/tokei/census/shuraku_data/2015/ma/ (農業集落境界, 2015 農林業センサス), SHA256 in `SHA256SUMS` | 地域の農業を見て・知って・活かすDB terms: free reuse, credit the source and the editor |
| `data/raw/maff_shuraku_2015/MA_format_index-2.xlsx` | same page, data format sheet | same |
| `data/raw/codh_edo_village/edo-village-20250917.csv` | https://geoshape.ex.nii.ac.jp/edo/village/dataset/edo-village-20250917.csv | CC BY-SA 4.0, 「江戸近世村統合データセット」（CODH作成） |
| `data/raw/codh_han/han-20250919.csv` | https://codh.rois.ac.jp/han/dataset/han-20250919.csv | CC BY 4.0, 『藩IDデータセット』（ROIS-DS人文学オープンデータ共同利用センター作成）doi:10.20676/00000465 |
| `data/raw/codh_av/han_index.html`, `resource_index.html`, `han/{H###,O##}.html` (281 pages) | https://geoshape.ex.nii.ac.jp/av/han/ and `/av/han/<ID>/`, fetched at ~1 request/s | CC BY-SA 4.0, 『幕末期近世村領域データセット』（CODH作成） 「幕末期近世村領域データ」（本田謙一氏）を加工 |
| `data/raw/codh_han_point/han_point_index.html` (408 rows, HTML table; no CSV offered) | https://codh.rois.ac.jp/han/point/ (藩代表点（居城・陣屋）データセット) | CC BY-SA 4.0 (CODH) |
| `data/raw/gsi_dem_png/z12/*.png` | `https://cyberjapandata.gsi.go.jp/xyz/dem_png/12/{x}/{y}.png`, bbox 138.55–140.15E, 35.15–36.45N, ~0.2 s between requests; 404 = all-sea tile | 国土地理院コンテンツ利用規約 (CC BY 4.0-compatible), credit "国土地理院 標高タイル" |
| ETOPO 2022 60s | already on disk, `mapdata_from_chronicle/raw/ETOPO_2022_v1_60s_N90W180_surface.tif` (not re-downloaded) | NOAA, public domain |

Required credit line for any output:
『幕末期近世村領域データセット』（CODH作成） 「幕末期近世村領域データ」（本田謙一氏）を加工 ·
農林水産省「地域の農業を見て・知って・活かすDB」農業集落境界データ（2015）を加工 ·
国立歴史民俗博物館「旧高旧領取調帳データベース」 · 『藩IDデータセット』（CODH） doi:10.20676/00000465

## Transformations

| Step | Script | Input → output |
|---|---|---|
| Inspect raw Honda files | `scripts/01_inspect.py` | stdout only |
| Restore per-record kokudaka (numeric `旧高（1）`, see NOTES §5) and aggregate per village × holder | `scripts/02_kokudaka_join.py` | → `data/interim/holdings_v2_records.csv`, `holdings_v2.csv` |
| Holder → CODH ID and type; CODH 石高 cross-check | `scripts/03_holders.py` | → `data/interim/holders.csv`, `codh_kokudaka_crosscheck.csv`; adds holder_id/type to `holdings_v2.csv` |
| Unzip MAFF (`unzip` into `data/interim/maff_extract/`), join KEY→AID, `make_valid`, dissolve by AID | `scripts/04_village_polygons.py` | → `data/interim/village_units.gpkg` (EPSG:4612) |
| Point-in-polygon, v1/v2 diff, spot-check sample, diagnostic plot | `scripts/05_checks.py` | → `data/interim/spotcheck_sample.csv`, `renders/diag_holder_type_japan.png` |

| Mosaic GSI DEM tiles (decode RGB elevation) | `scripts/06_fetch_gsi_dem.py` | → `data/interim/dem_musashi_z12_3857.tif` |
| Region layers: holders per polygon unit (hatamoto/religious expanded to Rekihaku names), province/district/holder-block dissolves, land mask (union of all MAFF settlements), castle points | `scripts/07_region_layers.py` | → `data/processed/musashi.gpkg` (EPSG:6677) |
| Styled render | `scripts/08_render_region.py` | → `renders/musashi_v*.png/.svg` |

Point coordinate not taken from a dataset: the Edo label sits at Edo Castle (35.6852 N, 139.7528 E, the modern Imperial Palace). It is a label anchor, not a boundary.

Run order (Python 3.12 venv in `.venv`; run scripts with `.venv/bin/python -I`):
```
scripts/02_kokudaka_join.py data/raw/honda_kyudaka/repo data/interim/holdings_v2.csv
scripts/03_holders.py data/raw/codh_av data/raw/codh_han/han-20250919.csv data/interim/holdings_v2.csv data/interim
scripts/04_village_polygons.py data/interim/maff_extract data/raw/honda_kyudaka/repo data/interim/village_units.gpkg
scripts/05_checks.py data/raw/honda_kyudaka/repo data/interim renders
```

## Stage 3b additions (2026-11-12)

| Local path | Source | Licence |
|---|---|---|
| `data/interim/gsi_search_cache.json` | GSI 住所検索 API `https://msearch.gsi.go.jp/address-search/AddressSearch?q=…` (~0.4 s between requests) | 国土地理院コンテンツ利用規約 |
| `data/raw/jawiki_gun/*.wiki` | `https://ja.wikipedia.org/w/index.php?action=raw&title=<郡>` (20 district articles, spot-check only) | CC BY-SA 4.0 (Wikipedia) |
| `data/raw/codh_han_pages/H###.html` (263) | `https://codh.rois.ac.jp/han/<ID>/`: used only for each domain's jawiki link | CC BY 4.0 (CODH 藩ID) |
| `data/raw/jawiki_han/articles/*.wiki` (260) | raw wikitext of those linked domain articles, 1 req/s | CC BY-SA 4.0 (Wikipedia). **House, status and 表高 derive from these. Credit Wikipedia when shown.** |
| `data/raw/jawiki_han/藩の一覧.wiki`, `enwiki_List_of_Han.wiki` | looked at, not used (no structured table) | CC BY-SA 4.0 |

| Step | Script | Output |
|---|---|---|
| Location check | `scripts/09_geocheck.py <sample.csv> <out.csv>` | `data/interim/spotcheck_geo.csv`, `geocheck_500.csv` |
| District-table holder check | `scripts/10_wiki_gun_check.py data/raw/jawiki_gun` | stdout (results in NOTES) |
| Map 藩ID → jawiki title (from CODH pages, with `TITLE_FIX` corrections) and fetch articles | `scripts/11_fetch_jawiki_han.py data/raw/jawiki_han/articles` | `data/interim/han_jawiki_titles.csv`, raw wikitext (incl. 伊勢崎藩 for the corrected H092) |
| Manual castle-holder review (61 domains), evidence quoted per row | by hand from `data/raw/jawiki_han/articles/` | `data/interim/han_lords_reviewed.csv` (applied by 13 as overrides) |
| Parse castle holders + Rekihaku/表高 checks | `scripts/13_han_lords.py data/raw/jawiki_han/articles data/interim/han_lords.csv` | `han_lords.csv` |
| Data model: tenure, entities, romaji, lords | `scripts/12_enrich.py` (run after 13) | `data/processed/holdings.csv`, `holder_entities.csv`, `villages.csv` |

Full rebuild order: 02 → 03 → 04 → (11) → 13 → 12 → (06) → 07 → 08 → 14 → 15, scripted in `scripts/run_pipeline.sh`. 09/10 are checks; 06 fetches the DEM; 11 fetches articles for 13. Per-script detail: [docs/PIPELINE.md](docs/PIPELINE.md).

## Web demo (2026-11-12)

| Local path | Source | Licence |
|---|---|---|
| `web/vendor/maplibre-gl-4.7.1.css` | `https://cdnjs.cloudflare.com/ajax/libs/maplibre-gl/4.7.1/maplibre-gl.css`, inlined into the page by 15 | BSD-3-Clause (MapLibre) |
| (loaded at runtime, not stored) | `maplibre-gl@4.7.1` from cdnjs; `pmtiles@3.2.1` from unpkg; Google Fonts: Shippori Mincho, IBM Plex Sans, IBM Plex Sans JP | BSD-3-Clause; BSD-3-Clause; SIL OFL 1.1 |

| Step | Script | Output |
|---|---|---|
| Vector tiles (tippecanoe 2.49 + tile-join from the Ubuntu archive; Python fallback), hillshade overlay from the GSI DEM, per-unit holder details, legend/castle/label metadata | `scripts/14_build_web.py data/processed/musashi.gpkg data/interim/dem_musashi_z12_3857.tif 武蔵 web/musashi` | `web/musashi/region.pmtiles`, `hillshade.png`, `details.json`, `meta.json` |
| Inline the MapLibre CSS into the page template | `scripts/15_assemble_page.py web/musashi` | `web/musashi/index.html` (Artifact page), `preview.html` (local) |
| Publish | Artifact tool: page `index.html`; supporting files `region.pmtiles` (published as `region.pmtiles.wasm`, as the host serves only listed extensions), `hillshade.png`, `details.json`, `meta.json` | https://claude.ai/artifact/PopyWDz9QN1se5fv6axXoZ (private) |

All values shown in the web page come from `data/processed/` via 07 → 14. The page adds no data of its own except
UI text and the English castle names in `scripts/castle_names_en.json` (hand-romanised standard readings).

## English names (2026-11-12)

| Data | Source | Method |
|---|---|---|
| Domain readings | lead sentence of each domain's jawiki article (already on disk) | kana → pykakasi romaji; 20 hand overrides, each explained in `scripts/names_en_manual.json` |
| Province, district, house, lord and category readings | hand-written standard readings, `scripts/names_en_manual.json` | general reference knowledge; not cited per entry |
| Hatamoto, temple, shrine and intendancy names | `data/interim/names_llm_in_*.txt` → `names_llm_out_*.csv` (Musashi 2026-11-12; national batches `nat_rel_00–08`, `nat_ppl_00–02`, 11,010 names, 2026-11-13) | read by Claude Sonnet subagents with a confidence column; each output checked row-by-row against its input; unverified, shown with ≈ |
| District readings | lead sentence of each district's jawiki article (`17_fetch_jawiki_gun.py`, MediaWiki API, fetched 2026-11-13, ~1 req/s) | kana → romaji; 35 by hand |
| Lords on Keiō 4/1/1 and their readings | lords' own jawiki articles (`19_lord_candidates.py`, fetched 2026-11-13) → `lord_evidence*.jsonl` | decided by Claude subagents quoting the evidence (`lord_decisions_*.csv`); corrections and gap fills by the reviewing model (Claude Opus) from general knowledge, each with a note (`lord_review.csv`) |
| Any name not covered above | pykakasi 2.3.0 | automatic fallback, shown with ≈ |

jawiki text is CC BY-SA 4.0; only short facts (readings, names, dates) are carried into the outputs.

Output: `data/processed/names_en.csv` (`scripts/16_names_en.py`). `scripts/castle_names_en.json` was retired; castle labels now use the domain names.

## National web map (2026-11-13)

| Data | Source | Notes |
|---|---|---|
| `data/raw/gsi_dem_png/z5…z11/` | `https://cyberjapandata.gsi.go.jp/xyz/dem_png/{z}/{x}/{y}.png`, z5–11 over 122.5–146.5E, 23.5–46N, only tiles under land-bearing parents; 404 (all-sea) tiles listed in `missing.json` | 国土地理院コンテンツ利用規約, credit "国土地理院 標高タイル". Used for relief and for the land mask (land outside the register; lakes detected as exactly flat surfaces) |
| `web/japan/fonts/Noto Sans {Regular,Medium,Italic}/*.pbf` | `https://protomaps.github.io/basemaps-assets/fonts/…` (Latin, Latin Extended, punctuation ranges) | Noto Sans: SIL OFL 1.1 |

Steps: `21_relief.py` → `20_national_layers.py` → `22_build_national_web.py` → `15_assemble_page.py web/japan`. No geometry is
drawn by hand: villages are MAFF settlements grouped by Honda; "outside the register" land is the DEM land mask minus
MAFF land. The only coordinates typed in by hand are the three city label points (Edo, Kyōto, Ōsaka) and two region
label points (Ezo, Ryūkyū) in 22. Rekihaku confirmed on 2026-11-30 that the site, with its data files, may be published
(see "Rekihaku terms" below). Public since 2026-12-02 at https://bakumatsu.archivalatlas.org: the page and its data
files on Cloudflare Pages (project `bakumatsu`), the two `.pmtiles` files on Cloudflare R2 (bucket `archivalatlas-tiles`,
under `bakumatsu/`, served at `tiles.archivalatlas.org`). Nothing Rekihaku-derived is on GitHub. The owner sent Rekihaku
the URL (第15条) on 2026-12-02, in reply to the 2026-11-30 thread.

## Software

Python 3.12 venv (`.venv`): geopandas 1.2.0, shapely 2.2.0, pyogrio 0.13.0, pyproj 3.8.0, rasterio 1.5.2,
pandas 3.1.1, numpy 2.5.4, scipy 1.18.1, matplotlib 3.11.2, pillow 13.0.0, openpyxl 3.1.5, requests 2.34.2,
lxml 6.1.3, pykakasi 2.3.0 (romaji), mapbox-vector-tile 2.2.0, pmtiles 3.8.1, mercantile 1.2.1 (web tiles).

## Rekihaku terms (read 2026-11-12)

Read: 国立歴史民俗博物館データベース利用規程 (歴博規第28号, 2004-07-27, last amended 2007-06-26;
https://www.rekihaku.ac.jp/assets/pdf/about/regulation/siryou_010.pdf, same text as db_kitei.pdf) and
データベース等取扱規程 (歴博規第29号; internal rules on who owns databases staff create, not about outside users).

| Article | What it says (paraphrase) | Bearing on this project |
|---|---|---|
| 第1条 | The databases are published to promote academic research and education | A non-commercial historical map fits the stated purpose |
| 第5, 10–12条 | Two services: れきはく1 (general, no registration) and れきはく2 (registered users, application, ID) | Registration duties apply only to れきはく2. The 旧高旧領 database is in the public tier (一般公開, no registration), so the れきはく2 duties don't apply |
| 第14条 | Use is free of charge | — |
| 第15条 | When publishing research results etc. that used a public database: state that the museum's database was used, and submit one copy of the publication to the Director | **Applies.** Credit is already in the map. For the website, Rekihaku asked for its URL when it goes live (reply 2026-11-30) |
| 第16条 | Respect copyright; follow the usage method set for each database; **no commercial use**; no privacy infringement; follow the Director's instructions | The map is non-commercial. Any database-specific usage rules were not found |
| — | Nothing on redistribution, derived data, data obtained via a third party, or open licences | Answered by Rekihaku, see the reply below |

Open question (2026-11-12, now resolved): Honda's repository republishes the Rekihaku export under CC BY-SA 4.0, which
allows commercial reuse, while 第16条 forbids commercial use. Publishing our derived CSVs in a public repo under CC BY-SA
would pass that tension on. Also, the database digitises Kimura Motoi's edited edition (日本史料選書, 近藤出版社), so the
edition itself may carry rights. Plain facts (village, holder, koku) are not copyrightable in Japan, but a database's
selection and structure can be. We asked Rekihaku. **Resolution:** the reply below. Rekihaku-derived data stays out of the
repository and is used only in the web map.

### Reply (2026-11-30)

From 大森 亘, 管理部総務課情報システム係, 国立歴史民俗博物館 (by email), answering our inquiry point by point:

| Question | Answer |
|---|---|
| 1. Publish the non-commercial web map publicly | OK |
| 2. The map ships per-village holder and kokudaka files to visitors (`details/`, `search.json`) | OK |
| 3. Redistribute the derived data (e.g. CSVs in a public repo) | Rekihaku cannot permit it: it is itself licensed only to distribute the data through the database (「当館もデータベースでの配信のみ許諾を受けている立場」). The reply does not say who holds the underlying rights; the Kimura Motoi edition (above) is our inference, not their statement. Option (b) is appropriate: publish the code and the non-Rekihaku data on GitHub, keep Rekihaku-derived data off GitHub, and use it only in the web map |
| 4. We obtained the data through Honda's GitHub copy | No problem |
| 5. Credit wording | A standard credit is fine; our existing credit line works |

第15条 still applies: send them the map's URL when it goes live.

The owner replied the same day (2026-11-30) accepting option (b) and promising the URL on launch. The inquiry had
described the map as showing holders at 慶応4年1月1日, with a screenshot, so that framing is what Rekihaku approved.

What follows for this project:
- The code and the non-Rekihaku data are published openly. Rekihaku-derived data (holders, kokudaka, and anything
  built from them) is used in the web map only, is not redistributed in the repository, and is non-commercial (第16条).
- `.gitignore` keeps the derived files out (audit in NOTES, "Rekihaku reply"). Some were committed before the reply,
  so the public repository starts from a fresh commit (2026-11-30); the earlier history is archived privately.
- Anyone rebuilding the data gets the Rekihaku part from Honda's repository (answer 4), as `scripts/run_pipeline.sh` does.

# Pipeline

Run every script from the project root as `.venv/bin/python -I scripts/<name>.py …`. `scripts/run_pipeline.sh`
runs the whole build in order. Downloads and licences are in [PROVENANCE](../PROVENANCE.md). The reasoning
behind each decision is in [NOTES](../NOTES.md). Outputs built from the Rekihaku holders and kokudaka stay local and
are never committed (Rekihaku's reply of 2026-11-30; README, "Credits and licences"); `.gitignore` enforces this.

```
data/raw ──02──▶ holdings_v2 ──03──▶ + holder IDs ─────────────┐
         ──04──▶ village_units.gpkg (polygons) ───────────────┤
         ──11──▶ jawiki articles ──13──▶ han_lords ───────────┤
                         han_lords_reviewed.csv (manual) ─────┘
                                                              ▼
                                        12 ──▶ data/processed/{villages, holdings, holder_entities}.csv
                                                              │
                     06 ──▶ DEM ─┐                            ▼
                                 └──────────── 07 ──▶ <region>.gpkg ──08──▶ renders/*.png|svg
                                                              └──14──▶ web/<region>/ ──15──▶ index.html
```

## National stages

| # | Script | Reads | Writes | What it decides |
|---|---|---|---|---|
| 01 | `01_inspect.py` | Honda repo | stdout | One-off inspection of Honda's CSVs (Shift_JIS) and xlsx. Findings are in NOTES §1–5 |
| 02 | `02_kokudaka_join.py <honda_repo> <out.csv>` | Honda `kyudaka` CSVs, Rekihaku sheet in Honda's xlsx | `data/interim/holdings_v2_records.csv`, `holdings_v2.csv` | Kokudaka per Rekihaku record comes from the **numeric `旧高（1）`** column. The text column zeroes annotated values and double-counts village-total rows (NOTES §5). Where the numeric column is 0 but the text is a plain positive number (41 records in 出雲), the text is used. Records are aggregated per village × holder string |
| 03 | `03_holders.py <codh_av> <han.csv> <holdings_v2.csv> <out_dir>` | CODH `av/han` pages, 藩ID CSV | `holders.csv`, `codh_kokudaka_crosscheck.csv`; adds holder_id/type to `holdings_v2.csv` | Maps Honda's 286 holder strings to CODH IDs: domains → `H###`, other categories → `O##`. Prints a WARNING for any village × holder that is 0 here but has koku in CODH (a value lost in 02) |
| 04 | `04_village_polygons.py <maff_extract> <honda_repo> <out.gpkg>` | MAFF 2015 settlements (unzipped), Honda KEY→AID table | `data/interim/village_units.gpkg` (EPSG:4612) | Village geometry = union of the MAFF settlements Honda assigns to each unit (AID). `make_valid` is applied before dissolving. **No geometry is drawn by hand** |
| 05 | `05_checks.py` | 02–04 outputs | spot-check sample, `renders/diag_holder_type_japan.png` | Point-in-polygon check (every positioned village falls in its own unit) and the v1/v2 kokudaka diff |
| 09 | `09_geocheck.py <sample.csv> <out.csv>` | GSI address search | `spotcheck_geo.csv`, `geocheck_500.csv` | Location check against modern place names (cached, retried) |
| 10 | `10_wiki_gun_check.py <jawiki_gun_dir>` | jawiki district articles | stdout | Holder check against 「幕末の知行」 tables |
| 11 | `11_fetch_jawiki_han.py <articles_dir>` | CODH 藩ID pages | `data/interim/han_jawiki_titles.csv`, raw wikitext | Which jawiki article describes each domain. `TITLE_FIX` corrects a wrong CODH link and says why |
| 13 | `13_han_lords.py <articles_dir> <out.csv>` | wikitext, `han_lords_reviewed.csv` | `data/interim/han_lords.csv` | Final house, status, 表高 and last two lords per domain (see [DATA_MODEL](DATA_MODEL.md#castle-holder-fields)). Rows that fail a check are left blank, not guessed. Manually reviewed rows override the parse |
| 12 | `12_enrich.py` | 02, 03, 13 outputs, Honda readings | `data/processed/holdings.csv`, `holder_entities.csv`, `villages.csv` | Tenure (fief / exempt / entrusted). Splits Honda's grouped hatamoto and religious holders into individual entities. Romaji from kana. Effective holder count per village |
| 19 | `19_lord_candidates.py` | `holder_entities.csv`, domain wikitext, lords' jawiki articles (MediaWiki API, cached in `data/raw/jawiki_lords/`) | `data/interim/lord_evidence.jsonl` | For domains with no dated 1868 lord: the last three lords in 歴代藩主 and every sentence of their articles that dates a succession, retirement or death in 1858–1871. Decides nothing. Subagents read the evidence and wrote `lord_decisions_{0,1,2}.csv` (lord, reading, confidence, quoted evidence); reviewer corrections and gap fills are in `lord_review.csv`. 12 merges both |
| 17 | `17_fetch_jawiki_gun.py` | `villages.csv`, jawiki (MediaWiki API, cached) | `data/raw/jawiki_gun_all/<郡ID>.wiki`, `data/interim/gun_jawiki_titles.csv` | Which article describes each district: the province must be in the breadcrumb or the first sentence |
| 18 | `18_gun_check.py` | 17 outputs, `holdings.csv` | `data/interim/gun_check_villages.csv`, `gun_check_provinces.csv` | National holder check against the 「幕末の知行」 tables (supersedes 10). Results in NOTES, "National holder check" |
| 16 | `16_names_en.py` | `holder_entities.csv`, wikitext leads (domains, districts), `scripts/names_en_manual.json`, `data/interim/names_llm_out_*.csv`, `lord_review.csv`, `lord_decisions_*.csv`, `lord_known_en.csv` | `data/processed/names_en.csv` | English name for every province, district, domain, house, lord and holder string, with the method that produced it (see [DATA_MODEL](DATA_MODEL.md#names_encsv)) |

13 must run before 12, because 12 merges castle-holder fields into `holder_entities.csv`. 19 reads 12's output and its
decisions feed back into 12, so on a fresh build 12 runs, then 19 (and the reading), then 12 again; the committed decision
files make the second pass unnecessary in practice. 17 runs before 16 and 18. 11, 17 and 19 need network access and are
skipped by `run_pipeline.sh` once their outputs exist.

## National web map

| # | Script | Writes | What it decides |
|---|---|---|---|
| 21 | `21_relief.py <relief.pmtiles> [--fetch-only \| --mask-only]` | `web/japan/relief.pmtiles`, `data/interim/dem_land.gpkg` | Fetches GSI 標高タイル z5–11 over Japan, descending only into tiles with land (4 connections, ≥0.2 s apart each). Hillshade per zoom from that zoom's own DEM (zoom-scaled exaggeration), WebP, transparent over sea. Land mask from z10: tiles' "no data" = sea; lakes (an exactly flat surface over ≥30 pixels) are removed |
| 20 | `20_national_layers.py <out.gpkg> [--resume] [--redo <layer> …]` | `data/processed/japan.gpkg` | National counterpart of 07. Rebuilds every layer by default; `--resume` keeps finished layers after an interrupted run, and `--redo` rebuilds only the named ones (use either only if `holdings.csv` is unchanged). Provinces as of 1868-01 (陸奥 and 出羽 merged back from the Meiji split, which is kept as layer `meiji`). `outside` = DEM land not covered by any MAFF settlement (opened by 300 m, ≥1 km²): city cores, Ezo, Ryukyu. Needs 21's mask |
| 22 | `22_build_national_web.py <japan.gpkg> <out_dir>` | `japan.pmtiles`, `details/K##.json`, `entities.json`, `search.json`, `meta.json`, `fonts/` | Colours: each domain a shade of its status family (tozama ochre/olive, fudai blue, shinpan gold) by greedy graph colouring, so domains within 2 km of each other in the same family differ. Villages carry `hs` (all fief holders) so any holder can be highlighted with one style expression. Click details sharded by province |
| 15 | `15_assemble_page.py web/japan [--tiles-base URL]` | `index.html`, `preview.html` | As for Musashi. `--tiles-base` points the page at `japan.pmtiles` and `relief.pmtiles` stored elsewhere (e.g. an R2 bucket, which needs a CORS rule allowing GET with a `Range` header from the site's origin); by default they sit beside the page |

Preview: `python3 scripts/serve.py web/japan 8766` and open `/preview.html` (the page reads tiles with HTTP range
requests, which `serve.py` supports). To rehearse tiles on a separate host, build with
`--tiles-base http://localhost:8768` and also run `serve.py web/japan 8768 --cors` (`japan-tiles-cors` in `.claude/launch.json`). Labels for castles, districts and villages are map text layers with self-hosted
Noto Sans glyphs for Latin; kanji and kana are drawn with the viewer's own fonts (`localIdeographFontFamily`). Province,
city and region names are DOM labels so they can use the serif display face.

Shareable links: the URL hash always describes what is on screen, `#map=zoom/lat/lng&v=<village unit AID>&e=<holder
entity ID>` (any part optional). A link with `v` but no `map` flies to the village; one with only `e` frames that
holder's land.

## Region stages (Musashi so far; retired 2026-12-01)

No longer run by `run_pipeline.sh`: the national map contains all 2,257 Musashi units with identical holder data. The
scripts still work, for a static print-style render (08) or a single-region page (14). Musashi's commands:

```bash
PY=".venv/bin/python -I"
$PY scripts/06_fetch_gsi_dem.py 12 138.55 35.15 140.15 36.45 data/raw/gsi_dem_png/z12 data/interim/dem_musashi_z12_3857.tif
$PY scripts/07_region_layers.py 武蔵 138.6 35.2 140.1 36.4 6677 data/processed/musashi.gpkg
$PY scripts/08_render_region.py data/processed/musashi.gpkg data/interim/dem_musashi_z12_3857.tif renders/musashi_v4
$PY scripts/14_build_web.py data/processed/musashi.gpkg data/interim/dem_musashi_z12_3857.tif 武蔵 web/musashi
$PY scripts/15_assemble_page.py web/musashi && ln -sf region.pmtiles web/musashi/region.pmtiles.wasm
```

The Musashi page template was not updated after retirement (e.g. it lacks the tax-exempt koku label).

| # | Script | Writes | What it decides |
|---|---|---|---|
| 06 | `06_fetch_gsi_dem.py z lon0 lat0 lon1 lat1 <tile_dir> <out.tif>` | `data/interim/dem_<region>_z12_3857.tif` | Fetches and mosaics GSI 標高タイル (~38 m at z12) |
| 07 | `07_region_layers.py <国名> lon0 lat0 lon1 lat1 <epsg> <out.gpkg>` | `data/processed/<region>.gpkg` | Per polygon unit: holders ranked by kokudaka, with exempt plots excluded. Dissolves for province, district and largest-holder blocks. Land mask = union of all MAFF settlements; a small buffer closes prefecture seams. Castle points come from CODH 藩代表点 |
| 08 | `08_render_region.py <gpkg> <dem.tif> <out_stem>` | `renders/<stem>.png/.svg/_preview.jpg` | Static cartography: palette, hatching when the 2nd holder has ≥ 15% of the village's kokudaka, castle labels (English domain names from `names_en.csv`), title cartouche |
| 14 | `14_build_web.py <gpkg> <dem.tif> <国名> <out_dir>` | `region.pmtiles`, `hillshade.png`, `details.json`, `meta.json` | Web export. Tile layers and zooms: land/provinces z6–13, holder blocks z6–9, villages z10–13, districts z9–13. Full holder lists go in `details.json`, which loads on first click, not in tiles. Every label and name is exported in English and Japanese; the page has a language switch |
| 15 | `15_assemble_page.py <web_dir>` | `index.html`, `preview.html` | Inlines the vendored MapLibre CSS into `index.template.html`. `index.html` is the Artifact page; `preview.html` is a full document for local testing |

### Web demo notes

- **Tiles are cut with tippecanoe** (2.49, Ubuntu package `tippecanoe`): one run per layer with that layer's zoom range,
  `--detect-shared-borders` (neighbouring villages simplify identically, so no slivers) and no feature dropping, then
  merged with `tile-join`. Don't put per-feature `"tippecanoe": {minzoom, maxzoom}` keys in the GeoJSON instead: with
  them, 2.49 silently dropped ~85% of village polygons. After any tiler change, check that all 2,257 Musashi units are
  present at z10–13.
- **Python fallback** (`--python-tiler`, or automatic when tippecanoe is missing): shapely + mapbox-vector-tile +
  pmtiles writer. Polygons that turn invalid when snapped to the tile grid are repaired and kept as polygons
  (`polygonal`). The encoder's own repair returned GeometryCollections, which it dropped, and that blanked three z10 land
  tiles.
- **The page fetches the whole PMTiles file once** (4.1 MB for Musashi) and serves tiles from memory. Artifact pages
  may only fetch relative URLs, and range requests are not guaranteed there. On a static host, switch to the normal
  `pmtiles://https://…` range-request source so that only tiles in view load.
- The Artifact host serves only listed file extensions, so the tiles are published as `region.pmtiles.wasm`. The
  bytes are unchanged, and locally that name is a symlink.
- Labels are DOM markers, not map text layers, because the page has no glyph server.

## Scaling to other regions

1. Choose a frame bbox that covers the focus province plus its neighbours (they are drawn muted), and a projection
   for static renders (the Japan Plane Rectangular CS zone).
2. Run 06 → 07 → 08 / 14 → 15 with those parameters. The five domains with their own hue are chosen automatically
   (largest kokudaka as main holder in the focus province), and castle labels use the domain names in `names_en.csv`.
3. Add the new region's districts to `scripts/names_en_manual.json` (only Musashi's are there so far), and get
   readings for its hatamoto, temple and shrine names: export them as `data/interim/names_llm_in_<region>_*.txt`, have a
   model read them into `names_llm_out_*.csv` (same `ja,en,confidence` format), then rerun 16. Without this they fall back to
   pykakasi readings, which are poor for temple names. Both files are lists of Rekihaku holder names, so they stay local.
4. Before showing the region, review its domains' castle-holder rows: `lord_parse` other than `ok`/`reviewed`
   (see [DATA_MODEL](DATA_MODEL.md#castle-holder-fields)). The 61-domain review was national, so all 263 domains already
   have a status.

A national web map needs a different layout from a single region, with tippecanoe and range requests:
blocks nationwide at low zoom, villages from about z9, and details sharded per province (see NOTES, "Web app:
proposed architecture").

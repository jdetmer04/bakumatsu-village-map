#!/bin/bash
# Rebuild everything from data/raw/ in dependency order (see docs/PIPELINE.md).
# Network steps (06 DEM tiles, 11 jawiki articles) are skipped when their outputs already exist.
# Checks (05, 09, 10, 18) are not run here; they write diagnostics, not inputs.
# Usage: scripts/run_pipeline.sh            (from the project root)
set -euo pipefail
cd "$(dirname "$0")/.."
PY=".venv/bin/python -I"

# Stage 1–2: kokudaka per village × holder, holder IDs, village polygons
[ -d data/interim/maff_extract/MA0001_2015_2015_01 ] || \
  for z in data/raw/maff_shuraku_2015/MA0001_2015_2015_*.zip; do unzip -oq "$z" -d "data/interim/maff_extract/$(basename "$z" .zip)"; done
$PY scripts/02_kokudaka_join.py data/raw/honda_kyudaka/repo data/interim/holdings_v2.csv
$PY scripts/03_holders.py data/raw/codh_av data/raw/codh_han/han-20250919.csv data/interim/holdings_v2.csv data/interim
$PY scripts/04_village_polygons.py data/interim/maff_extract data/raw/honda_kyudaka/repo data/interim/village_units.gpkg

# Stage 3b: castle holders (needs jawiki articles), then the enriched data model
[ -s data/interim/han_jawiki_titles.csv ] || $PY scripts/11_fetch_jawiki_han.py data/raw/jawiki_han/articles
$PY scripts/13_han_lords.py data/raw/jawiki_han/articles data/interim/han_lords.csv
$PY scripts/12_enrich.py
# Lords on Keiō 4/1/1 where the domain article gives no date: 19 gathers evidence from the lords' own articles; the
# decisions (data/interim/lord_decisions_*.csv, lord_review.csv) were made by reading it and are committed, so 12 just
# reads them. Re-run 19 only to refresh the evidence (it reads holder_entities.csv, so run it after a first pass of 12).
[ -s data/interim/lord_evidence.jsonl ] || $PY scripts/19_lord_candidates.py
# District articles: readings for 16 and the 「幕末の知行」 tables for the 18 check
[ -s data/interim/gun_jawiki_titles.csv ] || $PY scripts/17_fetch_jawiki_gun.py
$PY scripts/16_names_en.py   # English names (reads scripts/names_en_manual.json, names_llm_out_*.csv, lord_*.csv)

# Region: Musashi (frame bbox, focus province, EPSG:6677)
[ -s data/interim/dem_musashi_z12_3857.tif ] || \
  $PY scripts/06_fetch_gsi_dem.py 12 138.55 35.15 140.15 36.45 data/raw/gsi_dem_png/z12 data/interim/dem_musashi_z12_3857.tif
$PY scripts/07_region_layers.py 武蔵 138.6 35.2 140.1 36.4 6677 data/processed/musashi.gpkg
$PY scripts/08_render_region.py data/processed/musashi.gpkg data/interim/dem_musashi_z12_3857.tif renders/musashi_v4
$PY scripts/14_build_web.py data/processed/musashi.gpkg data/interim/dem_musashi_z12_3857.tif 武蔵 web/musashi
$PY scripts/15_assemble_page.py web/musashi
ln -sf region.pmtiles web/musashi/region.pmtiles.wasm

# National web map (relief/land mask first: 20 needs data/interim/dem_land.gpkg)
[ -s web/japan/relief.pmtiles ] || $PY scripts/21_relief.py web/japan/relief.pmtiles
$PY scripts/20_national_layers.py data/processed/japan.gpkg
$PY scripts/22_build_national_web.py data/processed/japan.gpkg web/japan
$PY scripts/15_assemble_page.py web/japan

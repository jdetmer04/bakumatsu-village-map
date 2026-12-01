# Tokugawa Domain Map — Gameplan (rough draft)

**Goal:** Map late-Edo (c. 1868) Japan from the bottom up, village by village, showing who held each village. The aim is a map that shows how fragmented holdings really were (exclaves, shogunal land mixed in with domains, villages split between several lords) instead of the usual tidy domain blobs. Visual target: the style of my Ottoman 1875 reference map (parchment ground, hillshade, muted seas, graded fills, white internal borders, serif small-caps labels).

**Ground rules for the agent**
- **Never draw or invent a border.** Every polygon and every attribute comes from a dataset, and its source is recorded.
- **Keep a `PROVENANCE.md`** that logs every download (URL, date, license) and every transformation step.
- **Check before building.** Several facts below haven't been verified yet (see "Unknowns"). Confirm them first and report back before investing in rendering.
- **Work in stages.** Get one province rendered end to end before scaling up.

---

## 0. Setup

- Use a Python environment (uv or venv) with:
  - geopandas, shapely, pyogrio, rasterio, numpy, pandas, matplotlib
  - mapclassify and contextily (optional)
- Folder layout:
  ```
  data/raw/        # untouched downloads, one subfolder per source
  data/interim/    # cleaned / joined
  data/processed/  # render-ready layers
  scripts/
  renders/
  PROVENANCE.md
  ```
- **ETOPO 2022** should already be on this machine from the Chronicle hex-map work. Find it. Don't download it again.

## 1. Acquire the data

**Primary source:** CODH *Bakumatsu-period Early Modern Village Territory Dataset* (幕末期近世村領域データセット)
- Landing page: https://geoshape.ex.nii.ac.jp/av/
- Integrated village dataset (merged with 日本歴史地名大系): https://geoshape.ex.nii.ac.jp/edo/village/
- Vector-tile viewer, for sanity checks: https://geoshape.ex.nii.ac.jp/av/vector/
- About 66,581 villages, Keio era (1860s). Both polygons and points.
- Rice yields (石高) come from Rekihaku's 旧高旧領取調帳 database.
- License: CC BY-SA 4.0. The boundary component follows MAFF's own terms. Required credit line:
  『幕末期近世村領域データセット』（CODH作成） 「幕末期近世村領域データ」（本田謙一氏）を加工
- Also look for CODH's **Han (domain) ID dataset**, which may give stable domain identifiers and attributes.

**Secondary / later sources:**
- Yale **Digital Tokugawa Lab** (Fabian Drixler): 60k villages, 1664 *and* c. 1868 time slices. No public download found. Look for a data release; otherwise this becomes a "write to them" item.
- **Natural Earth 10m** for the coastline and context outside Japan.
- **GSI (国土地理院)** data if a better coastline is needed.

## 2. Inspect the data (the most important step)

Answer these and write the answers into `NOTES.md` before going further:
1. **Formats:** what's actually there (GeoJSON / Shapefile / CSV / vector tiles only)? Which CRS?
2. **Holder attribute:** does each village record name its **holder(s)**: domain, shogunal land (幕府領/天領), hatamoto fief, temple/shrine land, etc.? This is the make-or-break question.
3. **Split villages (相給):** how are villages held by several lords represented? Several rows per village with partial kokudaka each? A count? The GISA 2022 paper (Honda?) says split villages share the same ID number. Confirm this.
4. **Coverage:** are Ezo/Hokkaido, Ryukyu and Tsushima included or missing?
5. **Join keys:** what links villages to the Rekihaku kokudaka data and to the han ID dataset?
6. **Error rate:** pick about 20 random villages and spot-check them against the vector viewer and Wikipedia/Japanese sources for known domains.

If there is **no** holder attribute, stop and report. The fallback is joining Rekihaku's 旧高旧領 database by village name, which is messier.

## 3. Build the data model

- **`villages`:** id, name (kanji + romaji), province (国), district (郡), geometry (polygon + point), total kokudaka
- **`holdings`:** village_id, holder_id, kokudaka_share, holder_type (domain / shogunal / hatamoto / religious / other)
- **`holders`:** id, name, type, seat (castle town), total kokudaka (calculated vs. official, if available), daimyo house, fudai/tozama/shinpan
- Keep Japanese names as the source of truth and add romanization in a separate column.

## 4. Derived layers

- **Domain polygons:** dissolve villages by majority holder. Keep exclaves; they're the point.
- **Fragmentation metrics per domain:** number of separate pieces, share of kokudaka outside the main body, distance of the farthest exclave from the castle town.
- **Split-village layer:** villages with more than one holder. Render them with hatching or pie/stripe fills.
- **Holder-type layer:** shogunal vs. domain vs. hatamoto vs. religious land.

## 5. Test render (one province first)

- **Pick a famously fragmented area.** Candidates: Musashi (around Edo, dense with hatamoto fiefs), Settsu/Kawachi, or Mino. Ask me if unsure.
- **Projection:** a Japan-appropriate projection, e.g. JGD2011 / a regional Lambert or UTM zone.
- **Layers, bottom to top:**
  1. parchment ground
  2. ETOPO hillshade (multiply blend)
  3. sea with an inner coastal glow
  4. village fills by holder
  5. white village edges (thin) and domain edges (thicker)
  6. castle-town points
  7. labels
- **Colour:** with hundreds of holders, don't give each one a unique colour. Colour by holder type, and use distinct hues only for the 5–10 largest holders in view. Hatch the split villages.
- **Output:** SVG + PNG to `renders/`. Look at the PNG and critique it (label collisions, legibility, colour clashes), then iterate.
- After that works: all of Japan at small scale, plus a few inset close-ups of the most fragmented areas.

## 6. Stretch goals

- **1664 vs. 1868 comparison**, if the Yale data becomes obtainable.
- **Interactive version:** web map (MapLibre + vector tiles) with hover showing village → holder(s) → kokudaka.
- **Map as data-viz:** kokudaka density per km² as a separate layer.

## Unknowns / risks

- Village boundaries are **2015 farming-community polygons** used as stand-ins. Rivers and coastlines are modern. Label the map honestly ("village extents approximated from modern boundaries").
- Some OCR errors remain in the source data.
- Romanizing names is error-prone. Flag anything uncertain instead of guessing.
- License: CC BY-SA means derived maps must be shared under the same license, with credit.

---

## Parked idea: Qing grain prices (phase 2)

- **Data:** Academia Sinica, Institute of Modern History, 清代糧價資料庫 (https://mhdb.mh.sinica.edu.tw/foodprice/). Monthly prefecture-level grain prices, 1736–1911, open access. The site seems to be query-based, so check whether bulk download exists or whether the agent would need to page through it (be polite about request rates). Also check the replication files of published papers (e.g. Gu & Kung, *JEH* 2021; Shiue & Keller) for cleaned panels.
- **Geometry:** CHGIS v6, prefecture-level time slices (c. 1820 is the standard one).
- **Map ideas:**
  - Correlate price series between prefectures, cluster them into "macro-markets", and compare with Skinner's macroregions (Ryavec, Henderson & Bowman 2023 found eleven or twelve).
  - Animate price shocks spreading across space: famines, the Taiping war.
- Treat this as a separate project folder once the Tokugawa pipeline works. A lot of the rendering code should carry over.

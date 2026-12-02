# Tokugawa village-holdings map

Who held each village in Japan on **Keiō 4, 1st month, 1st day (慶応4年1月1日), which is 25 January 1868**, and how much rice it was assessed at
(kokudaka). The map is built bottom-up from contemporary state records of about 66,500 villages and their individual lords.

**Live map: https://bakumatsu.archivalatlas.org** (English / 日本語)

## Status (2026-12-02)

| Piece | State |
|---|---|
| National data model (villages, holdings, holder entities) | Built: `data/processed/`. 66,581 villages, 97,779 holding records, 15,419 holder entities |
| Verification | 20/20 sample villages located within 2 km. Holders confirmed for 15/20, 0 contradictions (5 unconfirmable). See [NOTES](NOTES.md#20-village-spot-check-gameplan-26-now-done) |
| Castle holders (house, status, 表高) | 253/263 domains complete. 10 partial, where the sources are silent |
| Lord on 25 Jan 1868 | 240/263 domains, with source and confidence per row |
| English names | All provinces, 632/633 districts, all domains, houses and lords; all 12,907 holder names (model readings, marked ≈) |
| National holder check | 97.7% of 27,683 villages agree with the 「幕末の知行」 tables in jawiki district articles |
| Musashi static render | `renders/musashi_v4.png` / `.svg`. Retired from the pipeline 2026-12-01 (scripts kept, see [PIPELINE](docs/PIPELINE.md#region-stages-musashi-so-far-retired-2026-12-01)) |
| Musashi web demo | Retired 2026-12-01: the national map contains all of it. `web/musashi/` and a private Artifact remain |
| National web map | `web/japan/`: public since 2026-12-02 at https://bakumatsu.archivalatlas.org (Cloudflare Pages + R2; deploy with `scripts/deploy.sh`, see [HANDOFF](docs/HANDOFF.md)). Rekihaku agreed to public release on 2026-11-30. See [PIPELINE](docs/PIPELINE.md#national-web-map) |

## Documentation

| Document | What it covers |
|---|---|
| [docs/PIPELINE.md](docs/PIPELINE.md) | Every script: inputs, outputs, what it decides, the rebuild order, and how to add a region |
| [docs/DATA_MODEL.md](docs/DATA_MODEL.md) | The output tables field by field: tenure, holder entities, romaji flags, lord-parse status, known caveats |
| [PROVENANCE.md](PROVENANCE.md) | Every download (URL, date, licence) and every transformation; the required credit line |
| [NOTES.md](NOTES.md) | Research log: findings, design decisions and the evidence behind them, in the order they were made |
| [docs/NATIONAL_PLAN.md](docs/NATIONAL_PLAN.md) | National map: trial-build numbers, roadblocks and fixes, manual-work sizing, hosting costs |
| [initial/tokugawa-map-gameplan.md](initial/tokugawa-map-gameplan.md) | The original plan (a rough draft; deviations are recorded in NOTES) |

## Ground rules this project keeps

- **Never invent a border.** All village geometry is MAFF 2015 agricultural-settlement polygons, grouped by
  Honda's village-to-settlement keys. Province, district and holder "blocks" are dissolves of those polygons.
  Nothing is hand-drawn.
- **Every value traces to a source.** Kokudaka comes from the Rekihaku 旧高旧領取調帳 records, and holders from the
  same records. Castle-holder facts come from the jawiki article CODH links to each domain. Manual corrections live
  in one reviewed CSV, and each row quotes its evidence (`data/interim/han_lords_reviewed.csv`).
- **Uncertainty is flagged, not hidden.** Examples: `romaji_auto`, `lord_parse`, `generic_name` and `koku_source`
  (see [DATA_MODEL](docs/DATA_MODEL.md)).

## Layout

```
initial/                 gameplan
data/raw/                downloads, untouched (see PROVENANCE)
data/interim/            intermediate tables, caches, the manual review CSV
data/processed/          the data model (CSV) and per-region layer GeoPackages
scripts/                 numbered pipeline steps + run_pipeline.sh
renders/                 static maps (PNG/SVG) and diagnostics
web/vendor/              MapLibre stylesheet, inlined into pages at build time
web/musashi/             the retired Musashi demo (page template; build outputs are not committed)
web/japan/               the national map: page template; build outputs (tiles, relief, details, search) are not committed
mapdata_from_chronicle/  older downloads from a separate project; only the ETOPO tif is relevant
```

## Getting the data

The Rekihaku-derived data (holders and kokudaka) is not in this repository (see "Credits and licences"). To rebuild it,
clone Honda's repository, which carries the Rekihaku export, into `data/raw/honda_kyudaka/repo`:

```bash
git clone https://github.com/yaoyue00085856/Kyudaka_agrivillage.git data/raw/honda_kyudaka/repo
```

The other downloads (MAFF, CODH, GSI, Wikipedia) are listed with their URLs in [PROVENANCE](PROVENANCE.md). Then run
`scripts/run_pipeline.sh` (below). The model readings of hatamoto and temple names (`names_llm_out_*.csv`) are not
published either, as they are keyed by Rekihaku holder names; without them, 16 falls back to automatic romaji.

## Quick start

Python 3.12 venv in `.venv`, with geopandas, shapely, pyogrio, pyproj, rasterio, pandas, numpy, scipy, matplotlib,
openpyxl, requests, lxml, pykakasi, mapbox-vector-tile, pmtiles and mercantile (versions in
[PROVENANCE](PROVENANCE.md#software)).

```bash
scripts/run_pipeline.sh
```

To view the web map locally (an equivalent `japan-web` entry is in `.claude/launch.json`):

```bash
python3 scripts/serve.py web/japan 8766
```

Then open <http://localhost:8766/preview.html>. The national build needs about
6 GB of free memory for `20_national_layers.py`, so close heavy apps first.

## Credits and licences

Any output must carry this credit line (see [PROVENANCE](PROVENANCE.md) for each source's terms):

> 『幕末期近世村領域データセット』（CODH作成） 「幕末期近世村領域データ」（本田謙一氏）を加工 ·
> 農林水産省「地域の農業を見て・知って・活かすDB」農業集落境界データ（2015）を加工 ·
> 国立歴史民俗博物館「旧高旧領取調帳データベース」 · 『藩IDデータセット』（CODH） doi:10.20676/00000465 ·
> 国土地理院 標高タイル · Castle-holder details: Wikipedia (CC BY-SA 4.0)

The code and the non-Rekihaku data are published openly. The Rekihaku-derived data (holders, kokudaka, and anything
built from them) is used in the web map only. It is not redistributed in this repository, and it is non-commercial
under Rekihaku's rules. This follows Rekihaku's reply of 2026-11-30 (in [PROVENANCE](PROVENANCE.md#reply-2026-11-30)):
the public web map and the data files it ships to visitors (`details/`, `search.json`) are fine, but Rekihaku holds only
a licence to distribute the data as a database and so cannot permit redistribution. When the map goes live, its URL
goes to Rekihaku (第15条 of their database rules).

Licences: the code and docs are MIT ([LICENSE](LICENSE)). The data files in the repository are CC BY-SA 4.0, as they
derive from Wikipedia and CODH ([DATA_LICENSE](DATA_LICENSE.md), which lists them). The web map and renders carry no
single licence: their village outlines are CC BY-SA 4.0, and their holders and kokudaka are for non-commercial use only.

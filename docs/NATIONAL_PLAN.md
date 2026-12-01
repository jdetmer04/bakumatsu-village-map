# National map: plan

Status 2026-11-13: **national map built and previewed locally** (`web/japan/`, see PIPELINE "National web map").
**Rekihaku terms: settled (reply 2026-11-30, in PROVENANCE.md, "Rekihaku terms").** The public, non-commercial web
map is fine, including the holder and kokudaka files it ships to visitors. Rekihaku-derived data stays out of the
public repository (Rekihaku cannot permit redistribution), and the map's URL goes to Rekihaku when it goes live (第15条).

## Is a national web map feasible? Yes

Trial builds on the full dataset (2026-11-12, tippecanoe 2.49):

| | National |
|---|---|
| Village outlines | 59,808 units, 19.4 M vertices |
| Village tiles, z9–13 | 95 MB, built in 24 s; median tile 2–47 KB, largest 209 KB (z9) |
| Holder blocks (largest holder per unit, dissolved), z4–8 | 2,734 shapes, dissolved in 30 s; 3.4 MB; largest tile 315 KB |
| Click details (holder lists) | ~30 MB as one file; ~200 KB gzipped per province shard |
| Search index (66k villages: kanji, kana, romaji) | 4.6 MB, 1.1 MB gzipped, loaded on first search |
| GSI DEM tiles over land | 1,621 at z11, 5,870 at z12 |

A viewer loads only the tiles in view (~0.5–1.5 MB at a time). The limits are hosting, national-scale cartography and
the manual name/verification work, not data volume.

## Roadblocks and fixes

1. **Hosting.** The page must read the tile file in slices (HTTP Range requests).
   - *Local preview:* `scripts/serve.py` (Python's `http.server` ignores Range and sends whole files).
   - *Artifacts* cap files at 16 MB and versions at 256 MB / 511 files, and pages fetch whole files. A national build
     fits only if split into a z4–8 file plus ~8 regional village files fetched on first visit: workable for private
     review, sluggish on phones.
   - *Public:* Cloudflare R2 (tiles, relief) + Cloudflare Pages (page, JSON). See costs below. GitHub Pages is a poor fit
     (public repo or paid plan; 100 MB file limit), and Rekihaku-derived files must stay off GitHub (reply 2026-11-30).
2. **Colour for 263 domains.** Hue family by status (tozama warm earths, fudai cool blue-greens, shinpan golds), with
   lightness picked by graph colouring so adjacent domains (exclaves included) never share a shade. Shogunal, hatamoto and
   religious keep fixed hues. Highlighting a holder uses a per-village holder-ID property (avg 6 chars), so it works even
   for the shogunate's 11,873 units without an index.
3. **Labels.** Replace DOM markers with MapLibre symbol layers (collision handling). Latin glyph PBFs self-hosted; CJK via
   `localIdeographFontFamily` (system fonts) or a self-hosted subset of the ~3,000 kanji used. Village names from z12 off a
   label-point layer.
4. **Relief.** Pre-rendered hillshade raster tiles z5–11 from GSI DEM z11 (1,621 tiles, ~30 min at a polite rate), ETOPO
   below z5. Estimated 50–150 MB as raster PMTiles.
5. **Gaps; never invent borders.** Hokkaido and Ryukyu are not in the register: plain land, labelled as outside it.
   City cores (Edo, Osaka, Kyoto, Nagoya) have no MAFF settlements: take land from a real coastline (GSI or Natural Earth),
   draw these gaps as "urban area, not in the village register", label the city.
6. **Provinces.** The data uses the Meiji split of 1868-12 (陸奥 → 5, 出羽 → 2). For 1868-01, label 陸奥/出羽 (a dissolve of
   the new provinces) with the split as a secondary layer. *Decision needed.*
7. **Dense areas.** Kinai villages with 6+ holders: start hatching a zoom later, with finer lines; tile sizes are fine.

## Scaling the manual work

| Work | Size | Method |
|---|---|---|
| District readings | 633 | Fetch jawiki district articles (1 req/s, ~11 min); kana reading from the lead, as for domains; hand-fix failures |
| Holder name readings | ~12,000 left | ~12 Sonnet subagent batches of ~1,000; ≈ marked; spot-check each batch |
| Lord on Keiō 4/1/1 (25 Jan 1868) | 236 of 263 missing | Parse dated lord lists in the articles; subagents check the rest against the cited article text |
| Holder verification | 20 villages so far | 「幕末の知行」 tables in the same district articles → automated holder check, agreement rate per province; stratified location check per province |
| Romaji for 456 villages without kana | small | pykakasi, flagged |

**Progress (2026-11-13):** district readings 632/633 done; holder check done (97.7% agree); all 12,907 name readings
done; lords on Keiō 4/1/1 240/263. Provinces: labelled as on the snapshot date (陸奥, 出羽), the Meiji split shown
smaller (decided 2026-11-13). Build done 2026-11-13: japan.pmtiles 136 MB (z4–13), relief.pmtiles 154 MB (z5–11),
details 14 MB in 73 province files, entities 4.4 MB, search 5.4 MB. Still open: the check patterns in NOTES ("National
holder check"), a phone-layout pass, hosting.

## Order

1. **Rekihaku terms**: settled 2026-11-30 (web map OK; derived data off GitHub).
2. Data phase: district readings, national holder check, name readings, 1868 lords, province decision.
3. National build: blocks, colour scheme, symbol labels, relief tiles, coastline, sharded details. Preview with `scripts/serve.py`.
4. Hosting: Cloudflare; public release is allowed. The repository restarted from a fresh commit with no Rekihaku-derived files
   (NOTES, "Rekihaku reply"). On launch, send Rekihaku the URL.

## Hosting costs (Cloudflare prices checked 2026-11-12)

R2 free tier each month: 10 GB-months storage, 1 M Class A (writes), 10 M Class B (reads), and no egress fees.
Beyond it: $0.015 per GB-month, $4.50 per million writes, $0.36 per million reads.
Pages (free plan): 20,000 files per site, 25 MiB per file.

The national build is ~0.3 GB (2–3% of the free storage). One tile is one read; a visit loads roughly 100–300 tiles, so
10 M free reads cover roughly 30,000–100,000 visits a month. Past that, about $0.36 per extra 3,000–10,000 visits. A
Cloudflare cache in front of the bucket (needs a custom domain, ~$10/year) serves repeat tiles without counting as R2 reads.
R2 asks for a payment method on file even within the free tier.

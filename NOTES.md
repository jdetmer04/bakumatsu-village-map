# NOTES — data inspection (gameplan §2)

Status as of 2026-11-12: stages 0–2 done. Nothing rendered beyond one diagnostic plot
(`renders/diag_holder_type_japan.png`, matplotlib, not styled).

## TL;DR

- **The holder attribute exists.** Every village has up to 6 holders (`領分１…６`), normalised to 286 holder
  strings. All 286 map cleanly to CODH IDs: 263 domains → 藩ID `H###`, and 18 non-domain categories
  → `O##` (幕領, 旗本領分, 社寺領, …).
- **Village-level kokudaka is recoverable**, and we can rebuild it more accurately than CODH's published
  numbers (see §5). Total = **31.87M koku** (31.84M before the 出雲 fix of 2026-12-01), which is consistent with the known 旧高旧領 total (~30–32M).
- **Polygons are recoverable without CODH's vector tiles.** Honda maps MAFF 2015 農業集落 KEYs to village
  units. All 59,808 units get geometry, and every one of the 66,517 positioned village points falls inside
  its own polygon.

## 1. Formats and CRS

| What | Where | Format |
|---|---|---|
| Village points (66,581), holders | Honda `02_kyudaka_v2.01/01_Data/01_Village_point_data_v2.csv` | CSV, **Shift_JIS** (cp932); lon/lat columns. JGD2011 assumed (EPSG:6668); no CRS is stated |
| Polygon units (59,808), attributes only | `…/02_Village_polygon_field_v2.csv` | CSV, cp932, no geometry |
| MAFF KEY → polygon unit | `…/03_KEY_AID.csv` (139,792 rows) | CSV. KEY is 10 digits with a leading zero, so read it as a string |
| Geometry | MAFF 2015 農業集落境界 `rcom.shp` ×47 prefectures | Shapefile, **EPSG:4612 (JGD2000)**, UTF-8 |
| Rekihaku 旧高旧領取調帳 (97,359 records) | Honda `03_src/01_org/れきはくからのコピー形式.xlsx`, **Sheet1** | raw paste of web search results (pagination lines interleaved, NBSP padding on IDs 1–99) |
| Honda record ↔ Rekihaku ID, holder per record | `03_src/01_org/02_Base_Record_diff_v2.csv` | CSV, cp932 |

CODH publishes no bulk geometry file. Its "dataset" consists of Honda's GitHub data plus HTML pages and vector tiles.

## 2. Holder attribute ✅

- The date is **1 Jan 慶応4 (1868)** per Honda's PDF and the top-level README. The v2 README says 慶応3 (1867),
  so the sources conflict and the paper should settle it. v2 corrects Rekihaku (which reflects ~1869) back to
  the earlier date. 3,444 villages (5.2%) differ from v1, mostly Meiji names reverted to Keiō-era ones
  (大泉→庄内, 豊橋→吉田, 亀岡→亀山) and Aizu 預地 reassigned to 幕領.
- Honda states some deliberate choices: Kokura, Hamada and Shishido keep their pre-war holdings, and Shirakawa
  is recorded as without a lord.
- **The category collapse matters for the data model.** Honda merges all hatamoto into `旗本領分` and all
  temple/shrine land into `社寺領`. The original Rekihaku names survive in `reki_旧領名`: **3,966 distinct
  hatamoto names** and 8,796 religious ones. They are kept in `data/interim/holdings_v2_records.csv`.
- holder_type totals (koku): domain 23.95M · shogunal 4.39M · hatamoto 2.68M · religious 0.40M ·
  gosankyō (Hitotsubashi/Tayasu) 0.22M · kōtai-yoriai 0.07M · imperial 0.04M · court nobles 0.04M · other 0.04M.
- Shimizu has no entry, but only Hitotsubashi and Tayasu appear as 御三卿, so this probably reflects the data.

## 3. Split villages (相給) ⚠️ the gameplan assumption was partly wrong

There are **two separate mechanisms**, and they are easy to confuse:
- **相給 (several holders in one village):** `相給` in the point file is the count of distinct holders after the
  category collapse, distributed 1: 55,178 · 2: 10,265 · 3: 976 · 4+: 162. A village split among three hatamoto
  therefore shows as 相給=1. The true split count has to come from the Rekihaku records.
- **The "A" suffix on the AID** marks a **polygon shared by several villages** (`村数` > 1, 4,374 polygons).
  These are villages that Honda could not separate at MAFF settlement resolution. It is not 相給.
  One polygon can therefore hold several villages, each of which may have several holders.

## 4. Coverage

- Present: 73 provinces, including Tsushima (108 villages), Iki (22) and Oki. Provinces follow the **Meiji
  1868-12 split** (陸奥→陸奥/陸中/陸前/磐城/岩代, 出羽→羽前/羽後). That is anachronistic for 1868-01, so the map
  should either relabel them or note it.
- **Absent:** Ezo/Hokkaido (Matsumae's 49 villages here are its Date-district exclave in 岩代), Ryukyu, and
  Amami (the 383 unassigned Kagoshima settlements). Rekihaku does not cover them either.
- 64 villages have no coordinates and no polygon. They are mostly 新田 (reclaimed fields) plus one "〔…天保五年調…〕" entry.
- 9,777 MAFF settlements are not assigned to any village: Hokkaido 7,542, Okinawa 912, Amami 383, and small
  numbers elsewhere (islands, modern reclamation). They will show as gaps.

## 5. Join keys and kokudaka

`VID` (village) → `AID` (polygon unit) via `04_RekihakuRecord_VID_AID.csv`. AID → MAFF `KEY` via `03_KEY_AID.csv`.
Village records → Rekihaku via `02_Base_Record_diff_v2.番号.1`. Holder → CODH `藩ID` via the `ryobun` lists on
`geoshape.ex.nii.ac.jp/av/han/<ID>/` (scraped). CODH 藩ID dataset (`han-20250919.csv`) → domain names and aliases.
JK_ID in `edo-village-20250917.csv` → 日本歴史地名大系 (56k links). I have not used it yet.

**Kokudaka deviation from Honda/CODH.** I use Rekihaku's numeric `旧高（1）`, not the text field `旧高（2）`.
Cross-checked against CODH's per-village 石高 for the 55,178 single-holder villages:
54,954 agree to within 0.01 koku, and 224 differ:
- 181 are annotated values such as `２６８５．７５９・内１６３．２５８預処` that Honda/CODH parse as **0**. Ours are correct.
- 34 are Rekihaku "village total + per-holder sub-rows" that Honda/CODH **double-count**. Ours are correct.
- About 9 are genuine conflicts inside Rekihaku, e.g. K16G02S00158 numeric 1822 vs text 182. I flagged them and did not resolve them.
- *(2026-12-01)* This count missed 41 records in 出雲 whose numeric value is 0 while the text holds a plain number; they read as 0 here. 02 now takes the text there (+27,291 koku), and 185 differences remain. See "Pipeline review" below.
- 3,349 records are 0 koku legitimately (高ナシ, 無高, or measured in 坪 for land without a yield; 3,390 before the 出雲 fix).

Some annotations carry meaning I haven't modelled yet. `内…預処` means part of the village is 預所
(shogunal land administered by a domain). That could be a nice later layer.

## 6. Spot check

- Automated: every point lies inside its own polygon. Holder totals for 加賀 (1.336M), 仙台 (0.984M) and
  幕領 (4.39M) match the commonly cited figures. The diagnostic map puts 佐渡, 飛騨, 甲斐, 天草 and 日田 as shogunal,
  日光 and 高野山 as religious, Kantō as dense with hatamoto, and 生駒 at 矢島 (羽後), all as expected.
- Manual: 20 random holdings are in `data/interim/spotcheck_sample.csv`. **I have not yet checked them against
  outside sources.** Most look right from general knowledge. The one to verify first is
  `K04G05S00103 上総夷隅郡 笛倉 → 武蔵岩槻藩`.

## Resolved unknowns from the gameplan
- "Split villages share the same ID number": **No.** The shared ID (A suffix) means a shared polygon. 相給 is a column.
- Han ID dataset: found. Licence is **CC BY 4.0**, not BY-SA. 藩代表点 (castle and jinya points, codh.rois.ac.jp/han/point/,
  2026-08) exists and would supply castle-town points. Not downloaded yet.
- Yale Digital Tokugawa Lab: not investigated yet.

---

# Stage 5 — Musashi test render (2026-11-12)

Output: `renders/musashi_v3.png` (3300×3413 px, 220 dpi), `musashi_v3.svg` (40 MB, text kept as text),
`musashi_v3_preview.jpg`. v1 and v2 PNGs are kept for comparison.

**Numbers.** Musashi has 2,257 polygon units, 3,063 villages and 1.28M koku. The largest holders are 幕領 0.52M,
hatamoto 0.41M (1,150 individual hatamoto), 忍 92k, 前橋 62k (its old Kawagoe lands), 川越 53k and 社寺 50k.
1,060 units have more than one holder once hatamoto and temples are told apart (Honda's grouping hides most of these).

**Design decisions (please review):**
- **DEM:** GSI 標高タイル z12 (~38 m) instead of ETOPO 60″, which would have given only ~70 px across Musashi. ETOPO remains the
  choice for the all-Japan map.
- **Projection:** JGD2011 / Japan Plane Rectangular CS IX (EPSG:6677).
- **Colour:** by holder type, with separate hues for the 5 largest domains in view (Oshi, Maebashi, Kawagoe, Iwatsuki, Koga).
  Each polygon is filled by its largest holder by kokudaka.
- **Hatching** appears only when the 2nd holder has **≥15%** of the village's kokudaka, and it is drawn in that holder's colour.
  660 of the 1,060 multi-holder units are hatched. Without the threshold, a 1-koku shrine grant striped whole villages and the map
  became noise. The threshold is a cartographic choice, and the legend states it.
- **Neighbouring provinces** are drawn in neutral parchment with labels. Only Musashi is coloured.
- **Land mask** is the union of all MAFF settlements, so modern Tokyo Bay reclamation appears as land. Settlements with no village
  record are tinted grey and labelled in the legend. Edo's urban core is not made of villages, so the area around the Edo star
  shows whatever village units surround it. A proper Edo footprint (朱引 or 町方) would need another source.
- **Hillshade** is a multiply-style dark overlay (+ faint highlights) drawn *above* the fills. Matplotlib has no blend modes,
  and this reads the same as "hillshade under, multiply".
- **Labels:** romanised names only for well-known domain seats and provinces. District names stay in Japanese to avoid
  guessing readings such as 男衾 and 橘樹.
- **Castle points** come from the CODH 藩代表点 dataset, filtered to domains that exist as holders in 1868. Without the filter,
  extinct domains such as 喜多見, 玉繩 and 谷村 would appear.

**Known issues / next iterations:**
- No domain names on exclaves whose castle lies outside the frame (e.g. Maebashi's lands around Kawagoe). The legend carries them.
- Some urban MAFF units are very large. Shogunal purple covering modern Tokyo/Kawasaki looks blocky.
- No graded fills or kokudaka density yet (gameplan §6).
- The SVG is 40 MB, which is heavy for web use. The web map should use vector tiles anyway.
- The 20-village external spot check is still open.

---

# Stage 3b — verification, data-model enrichment, castle holders (2026-11-12)

## 20-village spot check (gameplan §2.6), now done
- **Location: 20/20.** A GSI place-name search puts the modern place name within 2 km of Honda's point (`scripts/09_geocheck.py`,
  `data/interim/spotcheck_geo.csv`).
- **Holder: 15/20 confirmed independently** against jawiki district (郡) articles, whose 「幕末の知行」 tables draw on
  角川日本地名大辞典 and 旧高旧領 (`scripts/10_wiki_gun_check.py`, raw wikitext in `data/raw/jawiki_gun/`). This includes
  split structure (寺庄 = 淀藩 + 旗本 + 寺社; 上三林 = 幕府領 + 館林藩) and the one I'd flagged, 笛倉 → 武蔵岩槻藩, which
  the 夷隅郡 table confirms (52 villages). The other 5 are in districts with no 知行 table, and each lies in the core territory
  of its domain. **0 contradictions.**
- **Location at scale (500 random villages):** 400 matched a modern place name. 359 are within 2 km, 16 are 2–5 km off,
  and 25 are more than 5 km off. Most of the 25 are substring false matches (schools, parks, 中地蔵 for 地蔵町). Exact-name
  matches beyond 5 km number about 9, i.e. **~2% misplaced by more than 5 km** (6% as a hard upper bound).

## Small-effort gains, now implemented (`scripts/12_enrich.py` → `data/processed/`)
- **除地 ≠ holder.** 11,571 religious records are 除地, tax-exempt shrine or temple plots (often 0 koku), not lordships.
  They get `tenure=exempt` and are excluded from split-village logic. Together with ungrouping (below), this gives
  **8,214 genuinely split villages nationally**. Honda's 相給 count is 11,403, because it counts shrine plots as holders
  but merges all hatamoto into one.
- **預所.** 1,908 shogunal records are `tenure=entrusted`, with `administered_by` (会津 92k koku, 大垣 66k, 福井 60k, 桑名, 松本, 高田…).
  This makes possible a "who actually governed it" layer.
- **Romaji** for every village, from Honda's kana reading (never from kanji): modified Hepburn with macrons.
  `romaji_auto`: 1 = auto, 2 = Honda marked the reading uncertain (?), 0 = no reading.
- **Geocheck at scale** (above). `scripts/09_geocheck.py` retries and caches, and can be rerun on any sample.

## Honda's grouping undone: individual holders (`holder_entities.csv`)
- **3,517 individual hatamoto** (HT####), from the names in Rekihaku 旧領名 with 知行/知行所/領分 suffixes stripped. The same
  name across provinces is treated as one person. That is usually right, since hatamoto held scattered fiefs, but a few
  namesakes may be merged.
- **11,623 religious holders** (RL#####), keyed by (name, province). 1,520 have generic names (社領, 寺領) and are flagged
  `generic_name`; they are not reliable as institutions.
- Domains keep their CODH 藩ID and the shogunate is O01. Shogunal intendancy names (代官 支配所) are kept in `holder_name` but
  not split, since the holder is the shogunate.
- The Musashi layers and render now use these entities.

## Castle holders (`scripts/13_han_lords.py` → `data/interim/han_lords.csv`, merged into holder_entities)
- Source: the jawiki article CODH links from each 藩ID page (codh.rois.ac.jp/han/<ID>/), section 歴代藩主. I take the final house
  block and record house, status (譜代/外様/親藩), 表高, and the **last two listed lords**. The lists carry no dates, so the
  1 Jan 1868 incumbent is one of those two.
- Checks: (a) the house surname must match the lord named in Rekihaku 旧領名 where one is given (43/49 match; the rest are flagged);
  (b) 表高 must be between 0.4× and 2× our computed kokudaka. This catches post-Boshin reductions like Sendai's
  `62万石→28万石`, where the last value is the punishment, not the January 1868 figure.
- **202/263 clean, 61 `needs_review`** (Kaga, Owari, Chōshū, Hikone, Sendai, Tosa…). That is 62% of domain kokudaka clean.
  The big ones are worth a manual pass with sources cited. Nothing has been filled in from memory.
- Musashi v4 labels castles with house · status · 表高, for clean parses only.

## Web app: proposed architecture (Musashi demo built 2026-11-12, see docs/PIPELINE.md)
Goal: zoomable, explorable, without ever loading everything at once.
- **Vector tiles as one static PMTiles file** (tippecanoe → PMTiles; no tile server), served from any static host.
  The zoom levels set what loads:
  - z4–7: dissolved holder blocks nationwide (domain, shogunal and hatamoto masses), plus castle points.
  - z8–10: simplified village polygons with a few attributes (top holder, type, split flag, koku).
  - z11–13: full-detail polygons. The browser only fetches tiles in view, so a zoomed-in session loads a few hundred KB.
- **Details on click, not in tiles:** the full holder list per village (names, tenure, kokudaka, 預所) comes from per-province
  JSON shards (~73 files, a few hundred KB each), fetched only when a province is first clicked.
- **Renderer:** MapLibre GL JS with the pmtiles protocol. Data-driven fills reuse the render palette, split villages use a
  `fill-pattern` hatch, and the hillshade is a raster PMTiles layer (GSI-derived; ETOPO for small scales).
- **Search:** lazy-loaded index of 66k village names (kanji, kana, romaji) plus holders. Click a domain to highlight all its exclaves.
- **Hosting:** fully static. A prototype limited to Musashi could be published as a private Artifact. The national build
  (likely 50–150 MB of tiles) needs real static hosting (GitHub Pages, Cloudflare R2…).
- **Tooling:** tippecanoe isn't installed here (it builds from source or via a package manager). The `pmtiles` CLI is a single binary.

## Castle-holder review (2026-11-12)
- All 61 `needs_review` domains were reviewed by reading their jawiki articles (the same ones CODH links). The results are in
  `data/interim/han_lords_reviewed.csv`: house, status, 表高 **as of 1 Jan 1868**, `lord_1868` where the article dates
  the reign, a `review_note`, and the `evidence` text each value came from. `13_han_lords.py` applies these as overrides.
- **Result: 253/263 domains have house + status + 表高 (98.5% of domain kokudaka).** 51 are `reviewed`, 202 `ok` (automatic), and
  10 `reviewed_partial`, where the article doesn't state the missing value: status for 八戸, 出羽松山, 西尾, 母里, 広瀬, 備中松山, 蓮池;
  表高 for 磐城平 (the article contradicts itself), 岸和田 and 西尾; nothing at all for 土佐新田 or 蓮池. These are left blank, not guessed.
- Recurring trap: the last value in an article's 石高 chain is often the **post-Boshin punishment** (仙台 62→28万石, 米沢 18.7→14.7,
  二本松 10.07→5.07, 桑名). The reviewed values use the pre-war figure, and `review_note` says so.
- Edge cases recorded in the notes: 会津 (CODH links the 斗南藩 section, but the 1868 holder is 会津松平家), 岩国 (formally a
  domain only from 1868-03), 喜連川 (5000石 but ranked as 10万石格), 願譜代 houses (相馬, 大村).
- **CODH link error found:** H092 伊勢崎 links to 篠塚藩, an extinct domain. It is corrected in `11_fetch_jawiki_han.py` (`TITLE_FIX`):
  伊勢崎 = 酒井家 · 譜代 · 2万石. A systematic check (article title must contain the domain name or alias) found no other bad links
  (田野口 → 奥殿藩 is legitimate: the same domain moved its seat).
- Automatic `ok` rows: a random 12 were checked against their source lines, and all were correct. One more fix: 表高 like
  `47万3千余石` (Fukuoka) now parse.
- Musashi v4 castle labels now cover reviewed domains too, and omit any part the sources don't give. The title now sits in a
  cartouche, and castles under it are skipped.

## Correction: snapshot date (2026-11-13)
Earlier sections say "1 January 1868". Honda's README dates the v2 holdings to **慶応4年1月1日**, which is the lunar-calendar
new year: **25 January 1868** (Gregorian). 1 January 1868 was 慶応3年12月7日. (Honda's v2 README says 慶応3年1月1日, which
contradicts the main README and is most likely a typo.) Lord and domain questions are judged at Keiō 4/1/1: e.g. 付家老
houses made domains on 慶応4年1月24日 (Inuyama, Imao, Tanabe, Matsuoka) are after the snapshot.

# National phase 1: data (2026-11-13)

## District articles and readings (`17_fetch_jawiki_gun.py`, `16_names_en.py`)
- 632 of 633 districts matched to their jawiki article (555 by bare title, 68 via disambiguation pages, 8 by search;
  見島郡 has no article). A match needs the province in the article's breadcrumb or first sentence: a looser test
  matched 常陸's 行方郡 to the Fukushima 行方郡. Spelling aliases: 奄藝→奄芸, 詫麻→託麻, 巌手→岩手, 西々条→西西条.
- Readings: 597 from the article lead (first reading; archaic 〜のこおり forms trimmed), 35 by hand
  (Musashi's Edo-period readings; leads with none; post-1868 renamings: both 埴生郡 = Hanyū, 安房 平郡 = Heguri).
  Districts are keyed by 郡ID because one name can read differently by province (海部郡: Ama in Kii, Kaifu in Awa).
  The -ura ending no longer takes a macron (Toyoura, Katsuura, Matsuura).

## National holder check (`18_gun_check.py`)
The 「幕末の知行」 tables in 345 district articles list holder groups and their villages. They are compiled from the
same 旧高旧領取調帳, so this tests our processing (village join, holder resolution, domain identity), not the register.
- 27,683 villages compared (42% of all; same-name villages within a district skipped as ambiguous).
  **97.7% agree exactly** (98.0% counting rows whose only difference is office/stipend land we don't classify);
  332 conflict (1.2%), 157 lack a holder the table lists (0.6%), 52 have an extra one. Median province 99.1%.
- Getting there needed checker fixes, not data fixes: footnotes inside labels; 「X藩預地」 = shogunal land entrusted to X;
  「尾張藩(太田代官)」 = Owari land under Owari's own intendant; renamed domains (津=安濃津, 加賀=金沢, 鶴岡=庄内,
  豊橋=三河吉田, 西大路=仁正寺, 竜岡=田野口, 野村=大垣新田; 武蔵's 金沢藩 = 六浦); domains created after Keiō 4/1/1
  (犬山, 今尾, 松岡, 田原本, 矢島, 静岡…), where our snapshot value is the right one; kōtai-yoriai ≈ hatamoto.
- Remaining patterns worth a look: Kokura-Shinden (千束) land is folded into Kokura by Honda/CODH (25 villages);
  small Harima domains 安志 / 三日月 / 尼崎 / shogunal swapped (~40); 篠山 vs shogunal (23); 盛岡 vs 八戸 (17);
  関宿 vs hatamoto (14). Per-province figures: `data/interim/gun_check_provinces.csv`.
- **Where the 2.3% comes from** (2026-12-01; 624 villages; per-village list with the register text in
  `data/interim/gun_check_disagreements.csv`, Rekihaku-derived, not committed). Sorted by which side the register's
  旧領名 text supports, by substring match, so the split is approximate:

  | Cause | Villages | Share of 27,683 |
  |---|---|---|
  | Same holders except office/stipend land we don't classify | 83 | 0.30% |
  | Register names Wikipedia's holder; Honda reassigned it for Keiō 4/1/1 (e.g. 森対馬守（三ヶ月藩）領分 → 安志 in 8 villages, 斗南藩 → 八戸) | 153 | 0.55% |
  | Register names our holder; Wikipedia names another | 126 | 0.46% |
  | Wikipedia lists a holder the register lacks (likely from 角川日本地名大辞典) | 126 | 0.46% |
  | Checker misreads a footnote as a holder | 34 | 0.12% |
  | Other: lord named instead of domain, renames the checker misses, mixed (e.g. 久世鎌吉 = hatamoto to Honda, 関宿 to Wikipedia) | 102 | 0.37% |

  None traced to our own processing: in every sampled case our holder is Honda's. What this check cannot see is
  where Honda and the register agree with each other and are both wrong.
- ● (village contains temple/shrine land) agrees with "we have any religious record" for 88.9% of villages.

## Lords on Keiō 4/1/1 (`19_lord_candidates.py` → decisions → `12_enrich.py`)
- 236 domains had no dated lord. 19 collected dated succession sentences from the last three lords' articles; three
  subagents decided each domain, quoting the evidence, with confidence. Result: 240 of 263 domains now have a lord
  (27 reviewed + 202 from articles + 11 reviewer corrections/fills). Confidence: 177 high, 17 medium, 8 low.
- Reviewer corrections (`lord_review.csv`): 請西 was given the 小島 lord because the evidence was mislabelled
  (→ 林忠崇); 8 gaps filled where the answer is well known (浜松 井上正直, 彦根 井伊直憲, 淀 稲葉正邦, 備中松山 板倉勝静,
  唐津 小笠原長国, 鹿島 鍋島直彬, 徳山 毛利元蕃; 小浜 酒井忠氏 medium); two readings fixed.
- Edge cases kept as decided: 白河 blank (shogunal land at the snapshot, 阿部正静 having moved to 棚倉); 宍戸 blank
  (restored only in 慶応4年2月); 福山 阿部正方 low (died 慶応3年11月, death concealed, so nominal lord on the date);
  黒羽 大関増勤 low (predecessor died 慶応3年12月, formal succession 慶応4年3月); 徳島 蜂須賀斉裕 (died 慶応4年1月6日,
  after the snapshot).
- 23 still blank, mostly small branch domains (岩国, 生坂, 鴨方, 足守, 新谷, 蓮池, 杵築…). The page shows the house only.

## Name readings, national
All 12,907 hatamoto/temple/shrine/office names now have a Sonnet reading (11,010 in 12 national batches). Each output
was checked by script: one row per input line, same `ja` at the same position, no empty reading. ~14% are marked low
confidence. A 30-row random sample read well (e.g. 円頓寺 Enton-ji, 雀部錬之進 Sasabe Rennoshin [low]).

## Rekihaku reply (2026-11-30)
The 2026-11-12 reading of Rekihaku's database rules left redistribution and open licences unanswered (PROVENANCE,
"Rekihaku terms"), so we sent the museum an inquiry with the local national map as a demo. It asked five things:
publishing the map, the per-village data files the map ships, redistributing derived data, getting the data via
Honda's GitHub copy, and the credit wording. 大森 亘 (情報システム係) replied on 2026-11-30:
- Map public, including `details/` and `search.json`: OK. Honda's copy as the source: no problem. Our credit line: fine.
- Redistribution: not theirs to permit. Rekihaku is itself licensed only to distribute the data through its database
  (who holds the underlying rights is not stated; Kimura Motoi's edition is our guess). Code and non-Rekihaku data can go on
  GitHub; Rekihaku-derived data stays off it and is used only in the web map.
- The database is in the public tier (一般公開, no registration), so only 第14–16条 apply: free, credit, non-commercial,
  and send the URL when the map goes live (第15条).
- **Deviation from the gameplan:** it said derived maps and data are shared under CC BY-SA 4.0. Rekihaku-derived data
  is now not redistributed at all, and its use is non-commercial. Which licence the code and the non-Rekihaku data
  get is still open.

Audit of which files carry Rekihaku-derived data (holders, kokudaka, or anything built from them):

| Path | Rekihaku data? | Action |
|---|---|---|
| `data/raw/honda_kyudaka/repo/` (`03_src/01_org/*.xlsx` = the Rekihaku paste; `kyudaka` CSVs, `Base_Record_diff_v2` carry holders and koku) | yes | Already ignored (`data/raw/`); never committed. Rebuilt by cloning Honda's repo |
| `data/raw/` other (MAFF, CODH, GSI, jawiki) | no | Ignored as downloads |
| `data/interim/holdings_v2*.csv`, `holders.csv`, `codh_kokudaka_crosscheck.csv`, `gun_check_villages.csv`, `spotcheck_sample.csv` | yes | Ignored; never committed |
| `data/interim/han_lords.csv` | partly (`reki_lord`, `reki_check`, `koku_ratio`) | Ignored; never committed |
| `data/interim/names_llm_in_*.txt`, `names_llm_out_*.csv` (28 files) | yes: the distinct Rekihaku 旧領名 strings, some with koku inside, and their readings | Exceptions removed from `.gitignore`; untracked 2026-11-30 (local copies kept) |
| `data/interim/han_lords_reviewed.csv` | partly: 4 `review_note`s quote a lord's title from 旧領名 (H232, H234, H320, H334); the rest is jawiki | Tracked (12 needs it). Notes reworded 2026-11-30 |
| `data/interim/gun_check_provinces.csv` | partly: per-province agreement counts only, no holders or koku | Tracked; aggregate statistics |
| `data/interim/lord_*`, `han_jawiki_titles.csv`, `gun_jawiki_titles.csv` | no (jawiki, CODH) | Tracked |
| `data/interim/village_units.gpkg`, `dem_*`, `geocheck_*`, `spotcheck_geo.csv`, caches, `maff_extract/` | no (MAFF geometry, Honda village keys, GSI) | Ignored as build files |
| `data/processed/holdings.csv`, `holder_entities.csv` | yes | Ignored; never committed |
| `data/processed/villages.csv` | partly (`koku_total`, `n_holders`) | Ignored; never committed |
| `data/processed/names_en.csv` | partly (12,907 `name` rows are Rekihaku holder strings) | Ignored; never committed |
| `data/processed/musashi.gpkg`, `japan.gpkg` | partly (`villages` holder keys, `holder_blocks`/`blocks`; provinces, districts, land and castles are not) | Ignored; never committed |
| `web/musashi/details.json`, `region.pmtiles`(`.wasm`), `meta.json` | yes (meta: legend of holders) | Ignored; never committed |
| `web/japan/details/`, `entities.json`, `japan.pmtiles`, `meta.json` (koku totals) | yes | Ignored; never committed |
| `web/japan/search.json` | no (village names, readings, points) | Ignored as a build output |
| `web/*/hillshade.png`, `relief.pmtiles`, `fonts/`, `index.html`, `preview.html` | no (pages inline only the MapLibre CSS) | Ignored as build outputs |
| `renders/*.png`, `*.svg` | partly (maps drawn from holders) | Ignored |
| `renders/musashi_v4_preview.jpg` | partly: a picture of the map, not data | Tracked; Rekihaku allows the map itself |

`.gitignore` now also lists these files by name anywhere in the tree (and every `*.gpkg`, `*.pmtiles*`, `*.xlsx`).
The 28 `names_llm_*` files were then removed from the index (2026-11-30); the local copies stay, so local builds keep
their readings, while a fresh clone falls back to pykakasi for hatamoto and temple names. The earlier git history held
them, so the repository was restarted from a single fresh commit (2026-11-30). The old history, with them, is kept
privately: the original private GitHub repo and a local git bundle outside the project folder.

Licences, decided 2026-11-30: code and docs MIT (`LICENSE`); the committed data files CC BY-SA 4.0, since they derive
from Wikipedia and CODH and share-alike leaves no more permissive choice (`DATA_LICENSE.md`). The map and renders get
no single licence: village outlines CC BY-SA, holders and kokudaka non-commercial (Rekihaku). This replaces "Map: CC
BY-SA 4.0" on both pages and the bare "CC BY-SA 4.0" in the render credit. The 4 `han_lords_reviewed.csv` notes that
quoted a lord's title from 旧領名 now say only that the house matches the Rekihaku record.

## Pipeline review (2026-12-01)
A pass over 02–22 looking for silent data errors, testing each join and total against the outputs rather than reading
code alone. Fixed:
- **出雲 kokudaka read as 0.** 41 Rekihaku records have 0 in the numeric 旧高（1） but a plain number in the text column.
  02 now uses the text when the numeric value is 0 and the text is a positive number: +27,291 koku (松江 +13,746 to
  280,911; 広瀬 +8,850; 母里 +4,063; 不明 +632). National total 31,841,665 → 31,868,956. Everything else in
  `holdings.csv` is unchanged. Negative texts (美濃, deductions) and annotated ones (無高〔高…〕, 不記・…カ) stay 0.
- **03's CODH cross-check printed the gap but nobody read it.** It now prints a WARNING for any village × holder that is
  0 here but has koku in CODH. After the fix it reports none.
- **A rerun of 20 kept stale layers.** Layers already in `japan.gpkg` were skipped unless `--redo` was given, and
  `run_pipeline.sh` never gave it, so a data fix would not have reached the map. 20 now rebuilds by default; `--resume`
  is opt-in.
- **Koku with or without tax-exempt plots.** The map tiles counted fief land only, while the click panel and the
  national total included 除地 (29,456 koku nationally; 3,454 villages differed, by up to 917 koku). Decided: include
  exempt koku everywhere. The panel says so, e.g. "1,234 koku, including 12 tax-exempt". Largest-holder colouring and
  shares still use fief land only.
- Smaller: holders with equal koku came out in a different order on each build (now tie-broken by entity ID);
  `reki_id` was written as `3931.0`; 22 would have written invalid JSON (`NaN`) for a village with no total (none today).

Checked and sound: no join drops or duplicates rows (all 66,581 villages, 97,779 records, 15,419 entities and 59,808
polygons accounted for); holdings, village and entity totals agree; the 59 Rekihaku records Honda split across several
rows sum exactly to the original; all 8 domains whose status line names two statuses get the right final one (松代,
officially 外様 with 譜代 rank, shows as fudai: a judgement call); every polygon has click details and every search
entry has coordinates.
Also checked: 106 of 1,908 entrusted (預所) records (45,790 koku) have no administering domain ID, nearly all rightly so
(magistrates such as 神奈川奉行 and 浦賀奉行, or individual intendants); only 高知 is a domain the name lookup misses, and
the panel shows the text either way. Hatamoto spanning 5 provinces are Kantō bannermen with scattered fiefs, not
different people merged by name.
Left as is: 174 non-domain holding rows have no English reading (mostly land Honda moved from a named domain to
shogunal, e.g. 篠山藩 → 幕領; see "National holder check"); 3 MAFF settlements sit in two villages each.

## Page text: accuracy pass (2026-12-01)
"About this map" no longer calls the source "the 1868 land register". It now says (in both languages) that the
旧高旧領取調帳 was compiled by the Meiji government in its first years and survives in manuscript copies; that the
慶応4年1月1日 holders are Honda's reconstruction (his v2 README says 慶応3年1月1日 once, his data description and top
README say 慶応4); his stated exceptions (小倉, 浜田, 宍戸 shown with former lands; 白河 without a lord); that village
totals include tax-exempt plots; and that the 97.7% jawiki agreement checks our processing, not the register; it now also says where most of the other
2.3% comes from (see "National holder check"). Links to
the repo's issues page and these notes. Also: page metadata and a favicon, and a fix for a language switch made before
the map style loaded (it threw, leaving the panel untranslated).
- The Japanese panel printed the register's wording for each domain row while the map colours by Honda's holder, so
  e.g. 久崎村 read 「森対馬守（三ヶ月藩）」 on land shown as 安志 (~60 villages in 播磨, 摂津, 出雲). It now shows the
  domain the map uses, with the register's wording in small print (「取調帳：…」) wherever that names another domain:
  3,603 rows, mostly later names the register uses (大泉 = 庄内, 豊津 = 小倉, 斗南, 亀岡 = 亀山). English already showed
  the domain the map uses.

## Launch (2026-12-02)

Public at https://bakumatsu.archivalatlas.org (Cloudflare Pages for the page and data files, R2 behind
`tiles.archivalatlas.org` for the tiles; setup and traps in docs/HANDOFF.md). Before launch it was locked with
Cloudflare Access; desktop checks (tiles 206 with CORS, 古志村 = 3,025 koku, 吉田村 = 1,603 koku including 29
tax-exempt) and the owner's phone checklist both passed.

Owner-approved wording fixes to "About this map", made just before launch:
1. The English text named the register in Japanese script; it is now *Kyūdaka Kyūryō Torishirabechō* (so is the
   search-engine description).
2. "Mutsu and Dewa were split … at the end of 1868" was wrong in Western dates: the split was in the 12th month of
   Meiji 1, i.e. January 1869. The Japanese 「同年末」 is right in the old calendar and stays.
3. "Hover over one to see the original" is hidden on devices without hover (phones), rather than reworded.
4. The Japanese text gained two caveats the English had: villages sharing one outline, and uncertain lords marked.
5. The lord on the date: from the domain article where it gives the date, otherwise the lords' own articles (it
   said only the latter).

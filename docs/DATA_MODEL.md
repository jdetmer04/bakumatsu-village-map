# Data model

`scripts/12_enrich.py` writes three national tables to `data/processed/` (UTF-8 CSV). Region scripts (07, 14) derive
everything they draw from these tables plus the village polygons. The snapshot date is **慶応4年1月1日 (Keiō 4/1/1 = 25 January 1868 in the Gregorian calendar)**,
the date the Rekihaku 旧高旧領取調帳 describes.

Holders and kokudaka in these tables come from Rekihaku's database, so the tables are used in the web map only and are
not committed or redistributed (Rekihaku's reply of 2026-11-30; see PROVENANCE, "Rekihaku terms").

```
villages.csv  1 ──── n  holdings.csv  n ──── 1  holder_entities.csv
   VID                     VID, entity_id            entity_id
   AID ──▶ polygon unit (village_units.gpkg; one unit may hold several villages)
```

## Identifiers

| ID | Form | Meaning | Source |
|---|---|---|---|
| `VID` | `K09G06S00001` | Village: province K, district G, serial S | Honda / CODH |
| `AID` | `VID` or `VID` + letter | Polygon unit: one or more villages that share MAFF settlements and so can't be drawn separately. 66,581 villages → 59,808 units | Honda |
| `国ID`, `郡ID` | `K09`, `K09G06` | Province and district | Honda / CODH |
| `H###` | `H092` | Domain (藩), CODH 藩ID | CODH 藩ID dataset |
| `O##` | `O01`–`O18` | Non-domain category (`O01` shogunate, `O02` imperial, `O04` court nobles, `O07`/`O08` Hitotsubashi/Tayasu, `O09`–`O16` kōtai-yoriai and similar houses, `O17` other, `O18` unknown) | CODH |
| `HT####` | `HT1634` | One hatamoto (created here) | Name in Rekihaku 旧領名 |
| `RL#####` | | One religious institution in one province (created here) | (name, province) in Rekihaku 旧領名 |

`O05` (社寺領) and `O06` (旗本領分) are Honda's grouped categories. They stay as `codh_holder_id` on each holding row
for traceability, but every such row now points to an individual `HT`/`RL` entity.

## holdings.csv (97,779 rows): one Rekihaku record = one village × one holder

| Field | Meaning |
|---|---|
| `VID`, `AID`, `国ID`, `郡ID`, `村名` | The village |
| `entity_id` | The holder entity (see [holder_entities](#holder_entitiescsv-15419-rows)) |
| `holder_name` | Holder as written in the record, with suffixes such as 知行 / 領分 stripped. For the shogunate this keeps the intendancy (e.g. 神奈川奉行預所) |
| `holder_type` | `domain`, `shogunal`, `hatamoto`, `religious`, `gosankyo`, `kotai_yoriai`, `imperial`, `court_noble`, `other`, `unknown` |
| `honda_holder`, `codh_holder_id` | Honda's (grouped) holder string and its CODH ID, kept for traceability |
| `reki_旧領名` | Raw holder text from Rekihaku |
| `tenure` | `fief` (84,300): an ordinary holding. `exempt` (11,571): 除地, a tax-exempt plot (mostly shrine and temple land, often 0 koku). It is **not a lordship and not counted as a holder**. `entrusted` (1,908): 預所, shogunal land administered by a domain or an official |
| `administered_by`, `administered_by_text` | For `entrusted`: the administering domain's `H###` (if a domain) and the raw text |
| `kokudaka` | Koku for this record. Taken from Rekihaku's **numeric** `旧高（1）`, not the text `旧高（2）` (see NOTES §5), except where the numeric value is 0 and the text is a plain positive number (41 records in 出雲) |
| `koku_text` | Rekihaku's text value, including annotations such as `内…預処` |
| `koku_source` | `rekihaku` (97,453) or `honda` (326: Honda's own figure, used where the Rekihaku value was missing or had to be split between rows) |
| `reki_id` | Rekihaku record number (blank for the few Honda-only rows) |

## villages.csv (66,581 rows)

| Field | Meaning |
|---|---|
| `VID`, `国ID`, `国名`, `郡ID`, `郡名`, `村名`, `AID` | Identity and location in the province/district hierarchy |
| `よみ` | Kana reading (Honda) |
| `Longitude`, `Latitude` | Honda's village point (JGD2000/WGS84 degrees). Checks: 20/20 within 2 km; about 2% are more than 5 km off at scale |
| `romaji` | Modified Hepburn generated from `よみ` with pykakasi, never from kanji. ou/oo/uu become macrons, so readings that cross a morpheme boundary (お+うち) can be wrong |
| `romaji_auto` | `1` automatic (65,966). `2` Honda marked the reading uncertain with `?` (159). `0` no reading, so no romaji (456) |
| `koku_total` | Sum of `kokudaka` over the village's records |
| `n_holders` | Distinct holder entities, **excluding exempt plots**. More than 1 = genuinely split (相給): 8,214 villages. Honda counts 11,403, because it counts shrine plots but merges all hatamoto into one |
| `n_exempt_plots` | Number of 除地 records |

## holder_entities.csv (15,419 rows)

| Field | Meaning |
|---|---|
| `entity_id`, `name`, `holder_type` | See identifiers above. 263 domains, 3,517 hatamoto, 11,623 religious, plus the O-codes |
| `codh_holder_id`, `honda_holder` | Link back to the grouped source category |
| `n_villages`, `kokudaka`, `provinces` | National totals for the entity, and the provinces (`国ID`s) where it held land |
| `generic_name` | `True` for 1,520 religious entities with names such as 社領 / 寺領. These cannot be told apart, so do not treat them as one institution |
| castle-holder fields | Domains only. See below |

**Merging caveats.** One hatamoto name across several provinces is treated as one person, which is usually right
because their fiefs were scattered, but some namesakes will be merged. Religious entities are split by province, so
one temple with land in two provinces appears twice.

### Castle-holder fields

| Field | Meaning |
|---|---|
| `house` | The house holding the domain at the end of the period, e.g. 松平（奥平）家 |
| `status` | `fudai` 譜代, `tozama` 外様, `shinpan` 親藩 |
| `omotedaka` | 表高, the official (nominal) assessment in koku, as of Keiō 4/1/1. Post-Boshin reductions are deliberately not used. It can differ widely from the summed village kokudaka, which is the actual surveyed yield |
| `lord_1868` | The lord on Keiō 4/1/1 (25 Jan 1868). 240 of 263 domains; blank where the evidence doesn't settle it (e.g. 白河 was shogunal land at the snapshot) |
| `lord_source` | `reviewed` (27): from the domain article or hand review. `lord_articles:<high/medium/low>` (202): decided by a subagent from dated sentences in the lords' own articles (`19_lord_candidates.py`, `data/interim/lord_decisions_*.csv`). `review:<confidence>` (11): reviewer correction or gap fill, `data/interim/lord_review.csv` |
| `lord_evidence` | The quoted sentence(s) or reviewer note behind a non-`reviewed` value |
| `last_lords` | The last two lords in the article's list. The 1868 incumbent is one of them (articles list no dates) |
| `jawiki` | The source article: the one CODH links from the 藩ID page, with one correction (H092, see `11_fetch_jawiki_han.py`) |
| `lord_parse` | `ok` (202): parsed automatically and passed both checks (house surname matches the lord named in Rekihaku; 表高 within 0.4–2× our kokudaka). `reviewed` (51): read by hand, with evidence in `data/interim/han_lords_reviewed.csv`. `reviewed_partial` (10): read by hand, but the source omits a value, which is left blank |
| `review_note` | Why a reviewed value is as it is (e.g. `3万石格 (rank, not surveyed yield)`) |

The 10 partial domains: status is missing for 八戸, 出羽松山, 西尾, 母里, 広瀬, 備中松山 and 蓮池; 表高 is missing for 磐城平,
岸和田 and 西尾; 土佐新田 has nothing beyond its house.

## names_en.csv

English name for everything the map shows (`16_names_en.py`). Columns: `kind`, `key`, `ja`, `en`, `short`, `method`, `confidence`.

| kind | Rows | How |
|---|---|---|
| `province` | 76 | `manual`: standard readings |
| `district` | 632 | Keyed by `郡ID` (one name can read differently by province). `source_kana` (597): reading in the lead of the district's jawiki article. `manual` (35): Musashi's Edo-period readings (新座 Niikura), leads with no reading, post-1868 renamings |
| `domain` | 263 | `source_kana` (243): the kana reading in the lead of the domain's jawiki article, with the province prefix split off ("Shishido Domain (Hitachi)"). `manual` (20): leads with no reading or the wrong article (see `_domains_note` in the JSON). `short` = name without "Domain", used for castle labels |
| `house` | 179 | `manual`: e.g. 松平（奥平）家 → Matsudaira (Okudaira) |
| `lord` | 240 | `llm` (237): readings given with the lord decisions, with macrons restored on long surnames; given names of daimyo are often irregular, so these are approximate. `manual` (3) |
| `category` | 10 | `manual`: 幕領 → Shogunate (bakuryō), etc. |
| `name` | 12,907 | Hatamoto, temples, shrines, intendancies, administrators. All `llm`: read by Sonnet subagents in batches of ~1,000 (Musashi first, then the rest of Japan), `confidence` high/medium/low (about 14% low). `machine` (pykakasi) remains the fallback for any new name. Shown with ≈ on the map |

Readings of Japanese personal and temple names are genuinely ambiguous, so `llm` and `machine` rows are approximate. Spot
checks of the `llm` rows found them mostly right, with occasional slips (吉祥寺 given as Kichishō-ji, not Kichijō-ji).

## Region layers (`data/processed/<region>.gpkg`, from 07)

| Layer | Content |
|---|---|
| `villages` | One feature per polygon unit in the frame: identity (`AID`, `国名`, `郡名`, `村名`, `よみ`, `村数`), `holder1`/`type1`/`key1` and `holder2`/`type2` (largest and second holder), `share1`/`share2` (their shares of `koku_total`), `n_holders`, `holders_txt` (all holders), `n_settlements`/`n_parts`, `focus` (in the focus province) |
| `holder_blocks` | Dissolve of focus units by largest holder (`key1`) |
| `provinces`, `districts` | Dissolves of the units, so their borders are exactly the village edges |
| `land` | Union of all MAFF settlements (so modern reclaimed land shows as land) |
| `unassigned_land` | MAFF settlements with no village unit (drawn as land, without holder colour) |
| `castles` | CODH 藩代表点 points for domains in the frame |
| `frame` | The frame rectangle |

### Derived display rules (not data)

- **Fill colour** = the unit's largest holder by kokudaka. The five domains with the most such kokudaka in the focus province get their own hue (chosen automatically); everything else is
  coloured by holder type.
- **Hatching** appears when the second holder has **≥ 15%** of the unit's kokudaka (`SPLIT_MIN`). This is a
  cartographic threshold: without it, a 1-koku shrine grant would stripe a whole village. The legend states it.
- **Web tile fields:** `aid`, `c1`/`c2` (fill and hatch class), `nm` (kanji name), `rm` (romaji), `koku`, `nh` (holder count). Everything
  else comes from `details.json` on click.

## Known caveats

- **Geometry is modern.** Village shapes are 2015 agricultural settlements grouped by Honda. Boundaries are
  approximate, and urban areas with no settlements are gaps.
- **About 9 records conflict inside Rekihaku** (numeric vs text kokudaka). They are flagged in NOTES §5 and not resolved.
- **3,349 records are legitimately 0 koku** (高ナシ, 無高, or land measured in 坪).
- `内…預処` annotations (part of a village entrusted) are kept in `koku_text` but not yet modelled as separate
  entrusted rows.
- Romaji is generated automatically. Check `romaji_auto` before treating a reading as authoritative.

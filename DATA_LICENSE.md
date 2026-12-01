# Data licence

[LICENSE](LICENSE) (MIT) covers the code and documentation: `scripts/` (including the hand-written readings in
`scripts/names_en_manual.json`), the page templates in `web/*/index.template.html`, and the Markdown docs. It does not
cover the files below, which are licensed by their sources.

## CC BY-SA 4.0

These files are derived from CC BY-SA sources, so they are shared under the same licence,
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/):

| Files | Derived from |
|---|---|
| `data/interim/lord_evidence*.jsonl`, `lord_decisions_*.csv`, `lord_review.csv`, `lord_known_*.csv`, `han_lords_reviewed.csv` | Japanese Wikipedia domain and lord articles (quotes and facts read from them). Credit: Wikipedia contributors, CC BY-SA 4.0 |
| `data/interim/han_jawiki_titles.csv`, `gun_jawiki_titles.csv` | 『藩IDデータセット』（CODH, CC BY 4.0, doi:10.20676/00000465) and Japanese Wikipedia article titles |
| `data/interim/gun_check_provinces.csv` | Per-province agreement counts between our holders and the 「幕末の知行」 tables in Japanese Wikipedia district articles |

## Not covered: the web map and renders

The web map and the static renders (e.g. `renders/musashi_v4_preview.jpg`) combine sources under different terms, so
no single licence is given for them:

- Village outlines: 『幕末期近世村領域データセット』（CODH作成）「幕末期近世村領域データ」（本田謙一氏）を加工, CC BY-SA 4.0;
  農林水産省 農業集落境界データ（2015）を加工, under MAFF's terms.
- Holders and kokudaka: 国立歴史民俗博物館「旧高旧領取調帳データベース」, non-commercial use only under the museum's
  database rules (第16条). This data is not redistributed in this repository (see PROVENANCE, "Rekihaku terms").
- Domain points: 『藩IDデータセット』『藩代表点データセット』（CODH）. Relief: 国土地理院 標高タイル. Castle-holder details:
  Wikipedia (CC BY-SA 4.0).

Third-party files keep their own licences: `web/vendor/maplibre-gl-4.7.1.css` (BSD-3-Clause, MapLibre).

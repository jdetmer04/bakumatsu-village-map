# Hand-off: from a finished map to a public site (written 2026-12-01)

For the project owner and the next Claude session. It covers where things stand, the rules that must not be broken,
and the steps to a live site in order: who does each step, what "done" looks like, and the traps found so far.

## Where things stand

- **Public repo:** https://github.com/jdetmer04/bakumatsu-village-map (code, docs, non-Rekihaku data). `main` is
  pushed and clean as of `67b36bf`.
- **National map:** built in `web/japan/` and previewed locally (`python3 scripts/serve.py web/japan 8766`, then open
  `/preview.html`). It passed a pipeline review on 2026-12-01 (NOTES, "Pipeline review"): 41 zeroed records in 出雲
  restored, map layers now always rebuilt, and tax-exempt koku included and labelled everywhere.
- **Musashi demo:** retired; the national map contains all of it.
- **Hosted behind a lock (2026-12-02):** https://bakumatsu.archivalatlas.org, behind Cloudflare Access (owner's email,
  one-time PIN). Steps 1–4 below are done: desktop checks passed, and the owner went through the phone checklist
  on 2026-12-02 with no problems.
  Redeploy with `scripts/deploy.sh` (add `--tiles` after a rebuild changes the `.pmtiles` files).

## Rules that must hold (from Rekihaku's reply of 2026-11-30; PROVENANCE, "Rekihaku terms")

1. **Rekihaku-derived data never goes on GitHub.** That means holders, kokudaka and anything built from them: `data/`
   outputs, `web/japan/details/`, `entities.json`, `meta.json`, `japan.pmtiles`, `search.json`. `.gitignore` blocks
   them; don't force-add anything. **This also rules out GitHub Pages**, which serves from a repo.
2. **The site is non-commercial.** No ads, paid tiers or sponsorships tied to the data.
3. **Keep the credit line** on the page (it is already in the page footer and in README).
4. **When the site goes public, send Rekihaku its URL** (第15条). The owner promised this in their 2026-11-30 reply;
   answer in the same thread (it includes the 情報システム係 mailing list). A private, password-locked preview does
   not count as live. Keep contact addresses out of the repo.
5. The old history (`/home/jack/llm-sandbox/tokugawa-map-private.git`, `tokugawa-map-private-history.bundle`, and the
   private GitHub repo `bakumatsu-village-mapping`) contains Rekihaku data. Keep all three private.

## The hosting plan (Cloudflare)

Why Cloudflare: the two tile files (`japan.pmtiles` 136 MB, `relief.pmtiles` 154 MB) are read in slices (HTTP range
requests), and Cloudflare Pages caps files at 25 MiB. So the page and small files go on **Pages** and the two tile files
on **R2** (file storage). Both have free tiers far above this site's size (details and prices: docs/NATIONAL_PLAN.md,
"Hosting costs", checked 2026-11-12; recheck before relying on them).

```
map.<your-domain>    Cloudflare Pages   page, details/, entities.json, meta.json, search.json, fonts/   (~850 files, 25 MB)
tiles.<your-domain>  Cloudflare R2      japan.pmtiles, relief.pmtiles                                   (2 files, 290 MB)
```

### What was actually set up (2026-12-02)

- **Domain** `archivalatlas.org`, an umbrella for several future projects: each gets its own subdomain.
- **R2 bucket `archivalatlas-tiles`**, shared between projects; this map's files are under `bakumatsu/`
  (`https://tiles.archivalatlas.org/bakumatsu/japan.pmtiles`). CORS allows `https://bakumatsu.archivalatlas.org` and
  `http://localhost:8766`. The minimum TLS version is 1.2.
- **Pages project `bakumatsu`** (also reachable at `bakumatsu.pages.dev`), custom domain `bakumatsu.archivalatlas.org`
  via a proxied CNAME to `bakumatsu.pages.dev`.
- **Access application** covering `bakumatsu.archivalatlas.org`, `bakumatsu.pages.dev` and `*.bakumatsu.pages.dev`.
  The hostnames must be *public* hostnames; the "private hostnames" section is for WARP and gates nothing on the web.
- **Traps:** wrangler 4.170's `pages project create` tries to set up a Workers project instead, so the Pages project
  was created through the API (`POST /accounts/<id>/pages/projects`). Wrangler's OAuth login cannot manage Access or
  DNS (dashboard only). A brand-new domain looked up before the registry published it gets cached as "does not
  exist" for up to an hour (the home router did this), and the browser pane then blocks the tile host.
- Cloudflare adds its Web Analytics beacon (`static.cloudflareinsights.com`) to the page; it sets no cookies.

### Step 1: the owner (needs your accounts and payment details, so Claude can't do it)

- [ ] Create a Cloudflare account. Turn on two-factor authentication.
- [ ] Enable R2 in the dashboard. It asks for a payment method even on the free tier.
- [ ] Optional but recommended: buy a domain (~$10/year; Cloudflare Registrar sells at cost). Without one the tiles
      would come from an `r2.dev` address, which Cloudflare rate-limits and says is not for production use.
- [ ] Decide two hostnames, e.g. `map.example.org` (site) and `tiles.example.org` (tiles).
- [ ] Run `npx wrangler login` in a terminal and approve it in the browser. Claude then deploys with your login.
      Node 22 and wrangler 4.x are already installed here.

### Step 2: Claude (with the owner approving each upload)

- [ ] **R2 bucket** (e.g. `bakumatsu-tiles`); upload both `.pmtiles` files. If `wrangler r2 object put` refuses files
      this size, use the dashboard upload or rclone.
- [ ] **Connect the bucket to `tiles.<domain>`** (R2 → bucket → Settings → Custom domains).
- [ ] **CORS rule on the bucket**, so the page on `map.<domain>` may read slices of the tiles:
      ```json
      [{ "AllowedOrigins": ["https://map.<domain>"], "AllowedMethods": ["GET", "HEAD"],
         "AllowedHeaders": ["Range", "If-Match"], "ExposeHeaders": ["Content-Range", "Content-Length", "ETag"],
         "MaxAgeSeconds": 86400 }]
      ```
      Add `http://localhost:8766` too while testing locally against the real bucket.
- [ ] **Build the page against the bucket:** `.venv/bin/python -I scripts/15_assemble_page.py web/japan --tiles-base https://tiles.<domain>/`
- [ ] **Write `scripts/deploy.sh`** so redeploys are one command. It should:
      - copy `web/japan/` into a staging folder **without** the `.pmtiles` files;
      - rename **`preview.html` to `index.html`.** The `index.html` that 15 writes is a fragment made for the
        Artifact host, with no `<!doctype>`, charset or viewport; `preview.html` is the full document;
      - add a `_headers` file. `meta.json`, `entities.json`, `search.json` and `details/*` need a short cache with
        revalidation (e.g. `Cache-Control: public, max-age=300, must-revalidate`): during the 2026-12-01 rebuild a
        browser kept showing a stale `meta.json`, and visitors would too. `fonts/*` can be cached for a long time;
      - run `npx wrangler pages deploy <staging> --project-name <name>`;
      - rebuild the page **without** `--tiles-base` afterwards, so local preview keeps working.
- [ ] **Attach `map.<domain>`** to the Pages project.

### Step 3: lock it while testing (Cloudflare Access)

The owner wants to test on a real phone before launch. Putting the site behind Cloudflare Access is easier than
reaching the laptop's localhost from a phone, and it tests the real hosting (R2 range requests, CORS, caching) as well.

- [ ] Zero Trust → Access → Applications → add a self-hosted application for `map.<domain>`. Policy: allow the owner's
      email address; login method "one-time PIN" (a code is emailed). The free plan covers up to 50 users.
- [ ] Check in a private browser window that the page asks for the code. The tiles host stays open: it serves only
      tile slices, which Rekihaku has approved for the public map anyway.

### Step 4: test (owner on the phone, Claude on the desktop)

Phone checklist (iPhone Safari and/or Android Chrome, portrait and landscape):
- [ ] The map loads, pans and pinch-zooms; relief and villages appear at zoom ~10+.
- [ ] Tapping a village opens the panel; it scrolls, and can be dismissed or collapsed without trapping the map.
- [ ] Search: the keyboard doesn't cover the results; tapping a result flies to the village.
- [ ] The legend filter and holder highlight work by tap (there is no hover on a phone: anything shown only on
      hover, such as village tooltips and the ≈ explanations, is missing; decide whether that matters).
- [ ] The English/日本語 switch; the footer credit is readable.
- [ ] A shared link (`#map=…&v=…`) opens the same view.
- [ ] On mobile data: the first load is acceptable (note roughly how long).

Desktop: Claude repeats the existing checks against the live URL (no console errors, tiles 206 from `tiles.<domain>`,
the two villages from the review: 古志村 K48G02S00015 = 3,025 koku; 吉田村 K03G01S00027 = "1,603 koku, including 29
tax-exempt").

### Step 5: launch

- [x] The accuracy pass below is done; the owner approved five wording fixes on 2026-12-02 (NOTES, "Launch").
- [x] Remove the Access application (2026-12-02). Both addresses serve page and data without a login.
- [ ] Email Rekihaku the URL (第15条), replying to the 2026-11-30 thread. The owner sends it; a Japanese draft was
      written in the 2026-12-02 session.
- [x] Add the URL to README and the repo description.
- [x] Record the launch in NOTES and PROVENANCE (date, URL, hosting).
- [x] `og:image`: `web/japan/og.jpg`, a 1200×630 headless-Chromium screenshot of the live site at `#map=6.4/35.3/136.6`
      (Playwright's chromium in `~/.cache/ms-playwright`, `--use-angle=swiftshader`, `--virtual-time-budget=30000`, window
      1200×800 cropped to 630). Untracked like the other build outputs; `deploy.sh` ships it.

After a deploy, the custom domain can keep serving the previous copy of a path for up to the 5-minute cache time (seen on
2026-12-02 for `/` and `/og.jpg`); the per-deploy `*.bakumatsu.pages.dev` address shows the new one at once.

## Accuracy pass (done 2026-12-01; the owner reviews the wording before launch)

The data checks out internally (NOTES, "Pipeline review"). What remained was what the page *claims*. "About this map"
(both languages) now states:

1. **The date is Honda's reconstruction.** The register was compiled by the Meiji government in its first years and
   survives only in manuscript copies; Honda corrected its holders back to the start of 慶応4 from other references.
   His data description (`02_kyudaka_v2.01/データ説明_v1v2共通_20240413.pdf`) and top README say 慶応4年1月1日; one line
   in the v2 README says 慶応3年1月1日. The page says both, and repeats his caution that unclear villages may hold errors.
2. **Honda's stated exceptions** (v2 README): 小倉 and 浜田 shown with their former lands despite the Chōshū
   occupation of 1866; 宍戸 (abolished after the Tengu revolt, restored in the Boshin War) with its former lands; 白河
   without a lord, as a transfer of lords had not yet taken place.
3. **Village totals include tax-exempt plots**, listed separately and not counted as holders.
4. **How far to trust it:** 97.7% agreement with the jawiki 「幕末の知行」 tables (42% of villages), with the other 2.3%
   explained (mostly Honda's reassignments vs the register as written, or Wikipedia departing from the register; ~100
   unexplained; NOTES, "National holder check"). Stated as a check of the processing, not of the register or Honda.
5. **Where to report errors:** links to the repo's issues page and NOTES.

The lord on the date (240/263 domains) already marks medium/low confidence. Still not done: a check against a source
independent of the register (e.g. province or domain totals in a printed reference). Optional; it needs a source the
owner trusts.

## Small improvements

- Done 2026-12-01: `<meta name="description">`, Open Graph title and description, an inline SVG favicon. Also fixed: a
  language switch before the map style finished loading threw an error and left the panel in the old language.
- At launch: add `og:image` (an absolute URL to a screenshot on the site) so shared links show a picture.
- A screenshot at the top of README and the live link once launched.

## Useful facts for the next session

- Rebuild everything: `scripts/run_pipeline.sh` (needs ~6 GB of free memory at step 20; 13.5 GB of zram swap helps).
  Only the page: `.venv/bin/python -I scripts/15_assemble_page.py web/japan [--tiles-base URL]`.
- Rehearse a separate tile host locally: build with `--tiles-base http://localhost:8768`, run
  `scripts/serve.py web/japan 8768 --cors` (launch config `japan-tiles-cors`). A hidden browser pane draws nothing,
  so a test there can look like a failure.
- The local copies of the `names_llm_*` reading files are untracked but needed for English readings of hatamoto and
  temple names. Don't delete them.
- Commit and push only when the owner asks.

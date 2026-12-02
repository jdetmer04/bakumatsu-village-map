#!/bin/bash
# Deploy the national map to Cloudflare (see docs/HANDOFF.md, "The hosting plan").
#   page and small files -> Cloudflare Pages project "bakumatsu"  (https://bakumatsu.archivalatlas.org)
#   japan/relief.pmtiles -> R2 bucket "archivalatlas-tiles", under bakumatsu/  (https://tiles.archivalatlas.org)
# Needs `npx wrangler login` once. Rekihaku-derived files go to Cloudflare only, never to GitHub.
# Usage: scripts/deploy.sh            (page only)
#        scripts/deploy.sh --tiles    (also re-upload both .pmtiles files, after a rebuild changed them)
set -euo pipefail
cd "$(dirname "$0")/.."
PY=".venv/bin/python -I"
TILES_BASE="https://tiles.archivalatlas.org/bakumatsu/"
BUCKET="archivalatlas-tiles"
PROJECT="bakumatsu"

if [ "${1:-}" = "--tiles" ]; then
  for f in japan relief; do
    npx wrangler r2 object put "$BUCKET/bakumatsu/$f.pmtiles" --file "web/japan/$f.pmtiles" \
      --content-type application/octet-stream --remote
  done
fi

# Build the page against the tile host; always rebuild it without, so local preview keeps working
stage=$(mktemp -d)
trap '$PY scripts/15_assemble_page.py web/japan >/dev/null; rm -rf "$stage"' EXIT
$PY scripts/15_assemble_page.py web/japan --tiles-base "$TILES_BASE"

# index.html from 15 is a fragment for the Artifact host; preview.html is the full document
cp web/japan/preview.html "$stage/index.html"
cp -r web/japan/details web/japan/fonts web/japan/entities.json web/japan/meta.json web/japan/search.json web/japan/og.jpg "$stage/"
# og.jpg is the link-preview image (1200x630 screenshot of the live site; see docs/HANDOFF.md)
# Data files change on every rebuild: revalidate them (a stale meta.json was seen on 2026-12-01). Fonts never change.
cat > "$stage/_headers" <<'EOF'
/
  Cache-Control: public, max-age=300, must-revalidate
/index.html
  Cache-Control: public, max-age=300, must-revalidate
/*.json
  Cache-Control: public, max-age=300, must-revalidate
/details/*
  Cache-Control: public, max-age=300, must-revalidate
/fonts/*
  Cache-Control: public, max-age=31536000, immutable
EOF

npx wrangler pages deploy "$stage" --project-name "$PROJECT" --branch main --commit-dirty=true

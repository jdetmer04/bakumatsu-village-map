"""Assemble the web page: inline the vendored MapLibre stylesheet into the template.

Writes <dir>/index.html (published as the Artifact page; the Artifact host adds the document skeleton) and
<dir>/preview.html (same page wrapped in a full HTML document, for local testing with any static server).
--tiles-base sets where the national page reads japan.pmtiles and relief.pmtiles (e.g. an R2 bucket URL, which must
allow range requests from the page's origin); by default they are read from the page's own folder.
Usage: 15_assemble_page.py <web_region_dir> [--tiles-base URL]
"""
import sys
from pathlib import Path

d = sys.argv[1]
tiles_base = sys.argv[sys.argv.index("--tiles-base") + 1] if "--tiles-base" in sys.argv else ""
if tiles_base and not tiles_base.endswith("/"):
    tiles_base += "/"
css = Path("web/vendor/maplibre-gl-4.7.1.css").read_text(encoding="utf-8")
page = Path(f"{d}/index.template.html").read_text(encoding="utf-8").replace("/*MAPLIBRE_CSS*/", css).replace("__TILES_BASE__", tiles_base)
Path(f"{d}/index.html").write_text(page, encoding="utf-8")
Path(f"{d}/preview.html").write_text(
    '<!doctype html><html lang="en"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"></head><body>' + page + "</body></html>",
    encoding="utf-8")
print("index.html", round(len(page) / 1e3), "KB", "| tiles from", tiles_base or "the page's folder")

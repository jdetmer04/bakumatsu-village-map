"""Local static server with HTTP Range support, for previewing web builds.

Python's built-in `http.server` ignores Range headers and always sends the whole file. That is fine for the Musashi
demo (it downloads its 4 MB tile file once) but not for a national PMTiles file, which the map reads in small slices.
--cors lets pages on other origins read the files, as an R2 bucket with a CORS rule does; use it to test a page built
with `15_assemble_page.py --tiles-base` against a second local server holding the tiles.
Usage: serve.py <dir> [port] [--cors]     (default port 8000; binds to localhost only)
"""
import functools, os, re, sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

class RangeHandler(SimpleHTTPRequestHandler):
    # Declare UTF-8 for text: without it browsers read the pages as Windows-1252 and every kanji, "·" and "ō" turns to
    # mojibake (index.html is a fragment with no <meta charset>; the Artifact host adds one, this server doesn't).
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".html": "text/html; charset=utf-8",
                      ".json": "application/json; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                      ".css": "text/css; charset=utf-8"}
    cors = False

    def end_headers(self):
        if self.cors:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Expose-Headers", "Content-Range, Content-Length, ETag")
        super().end_headers()

    def do_OPTIONS(self):   # CORS preflight (a Range header can trigger one)
        self.send_response(204)
        if self.cors:
            self.send_header("Access-Control-Allow-Methods", "GET, HEAD")
            self.send_header("Access-Control-Allow-Headers", "Range, If-Match")
        self.end_headers()

    def do_GET(self):
        # "/" opens the full local page (preview.html), not the bare index.html fragment
        if self.path.split("?")[0] == "/" and os.path.isfile(os.path.join(self.directory, "preview.html")):
            self.send_response(302); self.send_header("Location", "/preview.html"); self.end_headers(); return
        super().do_GET()

    def send_head(self):
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        path = self.translate_path(self.path)
        if not m or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        a, b = m.groups()
        start, end = (size - int(b), size - 1) if not a else (int(a), min(int(b) if b else size - 1, size - 1))
        if start > end or start >= size:
            self.send_error(416); return None
        f = open(path, "rb"); f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        self.remaining = end - start + 1
        return f

    def copyfile(self, src, dst):
        n = getattr(self, "remaining", None)
        if n is None: return super().copyfile(src, dst)
        while n > 0:
            chunk = src.read(min(n, 1 << 16))
            if not chunk: break
            dst.write(chunk); n -= len(chunk)

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--cors"]
    d, port = args[0], int(args[1]) if len(args) > 1 else 8000
    RangeHandler.cors = "--cors" in sys.argv
    print(f"http://localhost:{port}/preview.html  (serving {d}{', CORS on' if RangeHandler.cors else ''})")
    ThreadingHTTPServer(("127.0.0.1", port), functools.partial(RangeHandler, directory=d)).serve_forever()

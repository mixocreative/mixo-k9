"""Serve the owner's drawing page (draw.html) over the breed photos and save what they draw. Local only.

Owner, 2026-12-16: draw the dog's structure (edge loops per part) right on top of the front and side photos, in the
browser, instead of me guessing it. The strokes are kept in photo pixels in images/<id>/drawing.json, one list per view.

  python blender/reference/draw_server.py [port]        (default 5190; .claude/launch.json "k9-draw")
GET  /                       -> draw.html
GET  /images/<id>/<view>.png -> the photo
GET  /api/drawing?id=<id>    -> drawing.json or {}
POST /api/drawing?id=<id>    -> writes drawing.json (the whole document the page sends)
Trap: binds 127.0.0.1 only; the id is checked against the images folder so a request cannot write outside it.
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(HERE, "images")


def breed_dir(query):
    breed_id = parse_qs(query).get("id", [""])[0]
    path = os.path.join(IMAGES, breed_id)
    if not breed_id or os.path.dirname(os.path.abspath(path)) != os.path.abspath(IMAGES) or not os.path.isdir(path):
        return None
    return path


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/", "/draw.html"):
            return self.send(200, open(os.path.join(HERE, "draw.html"), "rb").read(), "text/html; charset=utf-8")
        if url.path == "/api/drawing":
            d = breed_dir(url.query)
            if not d:
                return self.send(404, b"{}", "application/json")
            f = os.path.join(d, "drawing.json")
            return self.send(200, open(f, "rb").read() if os.path.exists(f) else b"{}", "application/json")
        if url.path.startswith("/images/") and url.path.endswith(".png"):
            f = os.path.abspath(os.path.join(HERE, url.path.lstrip("/")))
            if f.startswith(os.path.abspath(IMAGES)) and os.path.isfile(f):
                return self.send(200, open(f, "rb").read(), "image/png")
        self.send(404, b"not found", "text/plain")

    def do_POST(self):
        url = urlparse(self.path)
        d = breed_dir(url.query) if url.path == "/api/drawing" else None
        if not d:
            return self.send(404, b"{}", "application/json")
        doc = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        tmp = os.path.join(d, "drawing.json.tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1)
        os.replace(tmp, os.path.join(d, "drawing.json"))   # whole file or nothing: a crash mid-write keeps the last save
        self.send(200, b'{"ok": true}', "application/json")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5190
    print(f"k9 draw on http://127.0.0.1:{port}/?id=dachshund", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()

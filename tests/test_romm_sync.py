"""Integration-style test for romm_sync core against a mock RomM server.

Run from anywhere:  python3 tests/test_romm_sync.py
Uses temporary directories and never touches /storage or the SD card.
"""

import base64
import http.server
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.parse
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

root = tempfile.mkdtemp(prefix="rommtest-")
os.environ["ROMM_SYNC_DATA"] = os.path.join(root, "data")
os.environ["ROMM_SYNC_ROMS"] = os.path.join(root, "roms")
os.makedirs(os.environ["ROMM_SYNC_ROMS"])
os.makedirs(os.environ["ROMM_SYNC_DATA"])
import romm_sync as rs  # noqa: E402

AUTH = "Basic " + base64.b64encode(b"alice:secret").decode()

ROMS = [
    {
        "id": 10, "name": "Advance Test", "fs_name": "Advance Test (USA).gba",
        "fs_name_no_ext": "Advance Test (USA)", "fs_extension": ".gba",
        "platform_slug": "gba", "platform_fs_slug": "gba",
        "platform_display_name": "Game Boy Advance", "fs_size_bytes": 1024 * 300,
        "summary": "A test game", "path_cover_large": "/assets/romm/resources/cover.png?ts=2026-12-07 11:48:52",
        "missing_from_fs": False, "has_file_on_disk": True,
        "files": [{"id": 1, "file_name": "Advance Test (USA).gba", "file_size_bytes": 1024 * 300}],
        "metadatum": {
            "genres": ["Action"], "developers": ["TestDev"], "publishers": ["TestPub"],
            "first_release_date": 1609459200, "average_rating": 88,
        },
    },
    {
        "id": 11, "name": "Disc Test", "fs_name": "Disc Test",
        "platform_slug": "psx", "platform_fs_slug": "psx",
        "platform_display_name": "PlayStation", "fs_size_bytes": 1024 * 600,
        "summary": "Multi file test", "path_cover_large": None, "url_cover": None,
        "missing_from_fs": False, "has_file_on_disk": True,
        "files": [
            {"id": 2, "file_name": "Disc.cue", "file_size_bytes": 100},
            {"id": 3, "file_name": "Disc.bin", "file_size_bytes": 1024 * 600},
        ],
        "metadatum": {},
    },
    {
        "id": 12, "name": "Switch Game", "fs_name": "switch.nsp",
        "platform_slug": "switch", "platform_fs_slug": "switch",
        "platform_display_name": "Nintendo Switch", "fs_size_bytes": 10**9,
        "missing_from_fs": False, "has_file_on_disk": True, "files": [],
    },
]


def make_zip():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("Disc Test/Disc.cue", 'FILE "Disc.bin" BINARY\n')
        z.writestr("Disc Test/Disc.bin", b"B" * (1024 * 600))
    return b.getvalue()


ZIPDATA = make_zip()


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _auth(self):
        if self.headers.get("Authorization") != AUTH:
            self.send_response(401)
            self.end_headers()
            return False
        return True

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        p = u.path
        if p.startswith("/assets/"):
            if not self._auth():
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.end_headers()
            with open(os.path.join(REPO, "romm-sync-thumb.png"), "rb") as f:
                self.wfile.write(f.read())
            return
        if not self._auth():
            return

        def j(obj, code=200):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        if p == "/api/collections":
            j([{"id": 1, "name": "Handheld Picks", "rom_count": 3},
               {"id": 2, "name": "Empty", "rom_count": 0}])
        elif p == "/api/collections/smart":
            j([{"id": 7, "name": "Short games", "rom_count": 2}])
        elif p == "/api/collections/virtual":
            j([{"id": "genre:Action", "name": "Action", "type": "genre", "rom_count": 1}])
        elif p == "/api/roms":
            if q.get("favorite") == ["true"] and q.get("limit") == ["1"]:
                j({"items": [ROMS[0]], "total": 2, "limit": 1, "offset": 0})
                return
            if q.get("collection_id") == ["1"]:
                j({"items": ROMS, "total": len(ROMS), "limit": 250,
                   "offset": int(q.get("offset", ["0"])[0])})
                return
            if q.get("smart_collection_id") == ["7"]:
                j({"items": ROMS[:2], "total": 2, "limit": 250, "offset": 0})
                return
            if q.get("virtual_collection_id") == ["genre:Action"]:
                j({"items": ROMS[:1], "total": 1, "limit": 250, "offset": 0})
                return
            j({"items": [], "total": 0})
        elif p.startswith("/api/roms/") and "/content/" in p:
            rid = int(p.split("/")[3])
            if rid == 10:
                data = b"G" * (1024 * 300)
                ct = "application/octet-stream"
                fn = "Advance Test (USA).gba"
            elif rid == 11:
                data = ZIPDATA
                ct = "application/zip"
                fn = "Disc Test.zip"
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", ct)
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % fn)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_response(404)
            self.end_headers()


srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

# Stub the framebuffer dialog gauge so no console is needed.
dummy = type("D", (), {"stdin": io.BytesIO(), "wait": lambda self: 0})
rs.make_gauge = lambda t, s: (dummy, io.BytesIO())
rs.gauge_update = lambda p, pct: None
rs.gauge_close = lambda p, c: None

c = rs.RomMClient(f"http://127.0.0.1:{port}", "alice", "secret")
try:
    rs.RomMClient(f"http://127.0.0.1:{port}", "alice", "wrong").get_json("/api/collections")
    raise SystemExit("expected auth error")
except rs.AuthError:
    print("auth rejection OK")

entries = rs.list_collections(c)
print("entries:", [(e["kind"], e["label"], e["count"]) for e in entries])
assert [e["kind"] for e in entries] == ["fav", "collection", "smart", "virtual"], entries
roms = rs.fetch_roms(c, entries[1])
assert len(roms) == 3

state = rs.load_state()
for r in roms:
    sysname = rs.map_system(r)
    print("map", r["name"], "->", sysname)
    if not sysname:
        continue
    rs.download_and_install(c, r, sysname, state, "test")

base = os.environ["ROMM_SYNC_ROMS"]
print("files:", sorted(os.path.relpath(os.path.join(dp, f), base)
                       for dp, _dn, fs in os.walk(base) for f in fs))
assert os.path.exists(os.path.join(base, "gba", "Advance Test (USA).gba"))
assert os.path.exists(os.path.join(base, "psx", "Disc.cue"))
assert os.path.exists(os.path.join(base, "psx", "Disc.bin"))
assert os.path.exists(os.path.join(base, "gba", "images", "Advance Test (USA)-image.png"))
with open(os.path.join(base, "gba", "gamelist.xml"), encoding="utf-8") as f:
    gl = f.read()
assert "Advance Test" in gl and "<image>./images/Advance Test (USA)-image.png</image>" in gl
with open(os.path.join(base, "psx", "gamelist.xml"), encoding="utf-8") as f:
    gl2 = f.read()
assert "./Disc.cue" in gl2
st = rs.load_state()
assert "10" in st["roms"] and "11" in st["roms"]

rs.remove_installed(st, "10")
assert not os.path.exists(os.path.join(base, "gba", "Advance Test (USA).gba"))
assert not os.path.exists(os.path.join(base, "gba", "images", "Advance Test (USA)-image.png"))
with open(os.path.join(base, "gba", "gamelist.xml"), encoding="utf-8") as f:
    assert "Advance Test" not in f.read()
assert "10" not in rs.load_state()["roms"]
rs.remove_installed(st, "11")
assert not os.path.exists(os.path.join(base, "psx", "Disc.cue"))
assert not os.path.exists(os.path.join(base, "psx", "Disc.bin"))

# update_gamelist.py should insert once and be idempotent.
tmp_mod = os.path.join(root, "modules")
os.makedirs(tmp_mod)
gl_path = os.path.join(tmp_mod, "gamelist.xml")
with open(gl_path, "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0"?>\n<gameList>\n</gameList>\n')
for _ in range(2):
    subprocess.run([sys.executable, os.path.join(REPO, "update_gamelist.py"), gl_path], check=True)
with open(gl_path, encoding="utf-8") as f:
    out = f.read()
assert out.count("./RomM Sync.sh") == 1, out

print("ALL OK")
srv.shutdown()

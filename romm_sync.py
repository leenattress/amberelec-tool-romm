#!/usr/bin/env python3
"""RomM Library Sync for AmberELEC Tools menu.

Uses RomM username/password (HTTP Basic auth) entered at launch. Nothing
secret is ever written to disk; only the server URL and a small list of
tool-installed games are kept on the GAMES partition.
"""

import base64
import io
import json
import os
import termios
import shlex
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from xml.sax.saxutils import escape as xml_escape

APP_NAME = "RomM Library Sync"
DATA_DIR = os.environ.get("ROMM_SYNC_DATA", "/storage/roms/gamedata/romm-sync")
ROMS_DIR = os.environ.get("ROMM_SYNC_ROMS", "/storage/roms")
CONSOLE = os.environ.get("ROMM_SYNC_CONSOLE", "/dev/console")
KEYBOARD_FIRST = os.environ.get("ROMM_SYNC_KEYBOARD_FIRST", "") == "1"
STATE_FILE = os.path.join(DATA_DIR, "installed.json")
LOGIN_FILE = os.path.join(DATA_DIR, "login.json")
TMP_DIR = os.path.join(DATA_DIR, "tmp")
LOG_FILE = os.path.join(DATA_DIR, "romm-sync.log")

# RomM platform slug / fs_slug -> AmberELEC system folder.
# Anything whose slug already matches an AmberELEC folder works without an entry.
PLATFORM_ALIASES = {
    "sms": "mastersystem",
    "sega-master-system": "mastersystem",
    "sg1000": "sg-1000",
    "sg-1000": "sg-1000",
    "sega32x": "sega32x",
    "sega-32x": "sega32x",
    "segacd": "segacd",
    "sega-cd": "segacd",
    "megacd": "megacd",
    "genesis": "genesis",
    "megadrive": "megadrive",
    "mega-drive": "megadrive",
    "gamegear": "gamegear",
    "game-gear": "gamegear",
    "gameandwatch": "gameandwatch",
    "game-and-watch": "gameandwatch",
    "gb": "gb",
    "gbc": "gbc",
    "gba": "gba",
    "nes": "nes",
    "famicom": "famicom",
    "fds": "fds",
    "snes": "snes",
    "super-nintendo": "snes",
    "sfc": "sfc",
    "satellaview": "satellaview",
    "sufami": "sufami",
    "n64": "n64",
    "nintendo-64": "n64",
    "nds": "nds",
    "nintendo-ds": "nds",
    "virtualboy": "virtualboy",
    "virtual-boy": "virtualboy",
    "pokemini": "pokemini",
    "psx": "psx",
    "ps1": "psx",
    "playstation": "psx",
    "psp": "psp",
    "pspminis": "pspminis",
    "psp-minis": "pspminis",
    "neogeo": "neogeo",
    "neo-geo": "neogeo",
    "neogeocd": "neocd",
    "neo-geo-cd": "neocd",
    "ngp": "ngp",
    "neo-geo-pocket": "ngp",
    "ngpc": "ngpc",
    "neo-geo-pocket-color": "ngpc",
    "wonderswan": "wonderswan",
    "ws": "wonderswan",
    "wonderswancolor": "wonderswancolor",
    "wonderswan-color": "wonderswancolor",
    "wsc": "wonderswancolor",
    "pcengine": "pcengine",
    "pc-engine": "pcengine",
    "tg16": "tg16",
    "turbografx-16": "tg16",
    "turbografx16": "tg16",
    "pcenginecd": "pcenginecd",
    "pc-engine-cd": "pcenginecd",
    "tg16cd": "tg16cd",
    "turbografx-cd": "tg16cd",
    "supergrafx": "sgfx",
    "super-grafx": "sgfx",
    "pcfx": "pcfx",
    "pc-fx": "pcfx",
    "dreamcast": "dreamcast",
    "saturn": "saturn",
    "sega-saturn": "saturn",
    "3do": "3do",
    "3do-interactive-multiplayer": "3do",
    "cdi": "cdi",
    "philips-cd-i": "cdi",
    "atari2600": "atari2600",
    "atari-2600": "atari2600",
    "atari5200": "atari5200",
    "atari-5200": "atari5200",
    "atari7800": "atari7800",
    "atari-7800": "atari7800",
    "atari800": "atari800",
    "atari-800": "atari800",
    "atarilynx": "atarilynx",
    "atari-lynx": "atarilynx",
    "atarijaguar": "atarijaguar",
    "atari-jaguar": "atarijaguar",
    "atarist": "atarist",
    "atari-st": "atarist",
    "arcade": "arcade",
    "mame": "mame",
    "fbneo": "fbneo",
    "fbn": "fbneo",
    "finalburn-neo": "fbneo",
    "atomiswave": "atomiswave",
    "naomi": "naomi",
    "c64": "c64",
    "c128": "c128",
    "vic20": "vic20",
    "c16": "c16",
    "amiga": "amiga",
    "amigacd32": "amigacd32",
    "amiga-cd32": "amigacd32",
    "amstradcpc": "amstradcpc",
    "amstrad-cpc": "amstradcpc",
    "zxspectrum": "zxspectrum",
    "zx-spectrum": "zxspectrum",
    "zx81": "zx81",
    "msx": "msx",
    "msx2": "msx2",
    "pc88": "pc88",
    "pc-8800": "pc88",
    "pc98": "pc98",
    "pc-9800": "pc98",
    "x68000": "x68000",
    "x1": "x1",
    "coleco": "coleco",
    "colecovision": "coleco",
    "intellivision": "intellivision",
    "odyssey2": "odyssey",
    "odyssey": "odyssey",
    "vectrex": "vectrex",
    "channelf": "channelf",
    "supervision": "supervision",
    "gamate": "gamate",
    "gamepocketcomputer": "gamepocketcomputer",
    "gameking": "gameking",
    "megaduck": "megaduck",
    "pv1000": "pv1000",
    "scv": "scv",
    "arduboy": "arduboy",
    "pico-8": "pico-8",
    "pico8": "pico-8",
    "tic-80": "tic-80",
    "tic80": "tic-80",
    "wasm4": "wasm4",
    "wasm-4": "wasm4",
    "lowresnx": "lowresnx",
    "uzebox": "uzebox",
    "scummvm": "scummvm",
    "easyrpg": "easyrpg",
    "solarus": "solarus",
    "openbor": "openbor",
    "doom": "doom",
    "j2me": "j2me",
    "dos": "pc",
    "pc": "pc",
    "ms-dos": "pc",
    "ports": "ports",
    "homebrew": "homebrew",
}
# AmberELEC folder names that can be used directly when the RomM slug matches.
VALID_SYSTEMS = set(PLATFORM_ALIASES.values()) | {
    "nes", "snes", "gb", "gbc", "gba", "genesis", "segacd", "sega32x", "saturn",
    "dreamcast", "psx", "n64", "nds", "psp", "mame", "arcade", "atari2600",
    "atari7800", "atari800", "atari5200", "c64", "c128", "vic20", "amiga",
    "amstradcpc", "zxspectrum", "msx", "msx2", "pcengine", "pcenginecd", "tg16",
    "tg16cd", "neogeo", "ngp", "ngpc", "wonderswan", "wonderswancolor",
    "virtualboy", "vectrex", "intellivision", "odyssey", "coleco", "channelf",
    "scummvm", "pico-8", "doom", "easyrpg", "solarus", "ports", "homebrew",
    "pc", "fbneo", "atomiswave", "naomi", "3do", "cdi", "x68000", "zx81",
}
# Linux / DOS / desktop platforms that have no business on the handheld.
UNSUPPORTED_HINTS = {
    "switch", "n3ds", "3ds", "wii", "wiiu", "gamecube", "gc", "ps2", "ps3", "ps4",
    "ps5", "psvita", "vita", "xbox", "xbox360", "windows", "win", "mac",
    "android", "ios", "steam", "flash", "web", "browser",
}


# --------------------------------------------------------------------------
# UI helpers (dialog; AmberELEC's fbcon console + gptokeyb controller mapping)
# --------------------------------------------------------------------------
def _open_console():
    return open(CONSOLE, "wb", buffering=0)


def _run_dialog(args):
    """Run dialog: UI goes to stdout, result comes back on stderr (dialog default)."""
    con = _open_console()
    try:
        p = subprocess.Popen(
            ["dialog"] + args,
            stdin=subprocess.DEVNULL,
            stdout=con,
            stderr=subprocess.PIPE,
        )
        _, err = p.communicate()
        return p.returncode, (err or b"").decode("utf-8", "replace")
    finally:
        con.close()


def msgbox(title, text, ok_name="OK"):
    args = ["--title", title, "--ok-label", ok_name, "--msgbox", text, "0", "0"]
    _run_dialog(args)


def errbox(title, text):
    args = ["--title", title, "--msgbox", text, "0", "0"]
    _run_dialog(args)


def yesno(title, text, default_no=False):
    args = ["--title", title]
    if default_no:
        args.append("--defaultno")
    args += ["--yesno", text, "0", "0"]
    rc, _ = _run_dialog(args)
    return rc == 0


def menu(title, text, items, menu_height=10, default_item=None):
    """items: list of (tag, label). Returns tag or None on cancel/Esc."""
    args = ["--title", title]
    if default_item is not None:
        args += ["--default-item", default_item]
    args += [
        "--cancel-label", "Back",
        "--menu", text, "0", "0", str(menu_height),
    ]
    for tag, label in items:
        args += [tag, label]
    rc, out = _run_dialog(args)
    if rc != 0:
        return None
    return out.strip()


def checklist(title, text, items, menu_height=10):
    """items: list of (tag, label, on). Returns list of tags, or None on cancel."""
    args = [
        "--title", title,
        "--cancel-label", "Back",
        "--checklist", text, "0", "0", str(menu_height),
    ]
    for tag, label, on in items:
        args += [tag, label, "on" if on else "off"]
    rc, out = _run_dialog(args)
    if rc != 0:
        return None
    try:
        return shlex.split(out)
    except ValueError:
        return out.split()



def _keyboard_prompt(title, text, password, current):
    args = ["--title", title]
    if password:
        args.append("--insecure")
        args += ["--passwordbox", text, "0", "0", current]
    else:
        args += ["--inputbox", text, "0", "0", current]
    rc, out = _run_dialog(args)
    if rc != 0:
        return None
    return out.rstrip("\n")


# --- On-screen grid keyboard (D-pad/arrow keys + Enter) --------------------
KEY_ABC = [
    ["http://", "https://"],
    list("1234567890"),
    list("qwertyuiop"),
    list("asdfghjkl-"),
    list("zxcvbnm._/"),
    ["SHIFT", "SPACE", "DEL", "SYM", "OK", "ESC"],
]
KEY_SYM = [
    list("!@#$%^&*()"),
    list("-=+[]{};:'\""),
    list(",./<>?\\|`~"),
    list("_ :".replace(" ", "")),
    ["SPACE", "DEL", "ABC", "OK", "ESC"],
]
KEY_LABELS = {
    "SHIFT": "SHIFT", "SPACE": "SPACE", "DEL": "DEL", "SYM": "SYM",
    "ABC": "ABC", "OK": "OK", "ESC": "ESC",
}


def _console_size(fd):
    try:
        import fcntl
        import struct
        data = fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8)
        rows, cols, _, _ = struct.unpack("HHHH", data)
        if rows > 0 and cols > 0:
            return cols, rows
    except Exception:
        pass
    try:
        sz = os.get_terminal_size(fd)
        return sz.columns, sz.lines
    except Exception:
        return 80, 24


def _read_key(fd):
    """Read one key from the console fd. Returns ('UP'|'DOWN'|'LEFT'|'RIGHT'|
    'ENTER'|'ESC'|'BACKSPACE'|'CHAR', value) or None."""
    import select
    b = os.read(fd, 1)
    if not b:
        return None
    if b == b"\x1b":
        seq = b""
        while True:
            r, _, _ = select.select([fd], [], [], 0.06)
            if not r:
                break
            c = os.read(fd, 1)
            seq += c
            if c.isalpha() or c == b"~":
                break
        if seq in (b"[A", b"OA"):
            return ("UP", None)
        if seq in (b"[B", b"OB"):
            return ("DOWN", None)
        if seq in (b"[C", b"OC"):
            return ("RIGHT", None)
        if seq in (b"[D", b"OD"):
            return ("LEFT", None)
        if seq in (b"[H", b"OH", b"[1~"):
            return ("UP", None)
        if seq in (b"[F", b"OF", b"[4~"):
            return ("DOWN", None)
        return ("ESC", None)
    if b in (b"\r", b"\n"):
        return ("ENTER", None)
    if b in (b"\x7f", b"\x08"):
        return ("BACKSPACE", None)
    if b in (b"\t",):
        return None
    try:
        ch = b.decode("utf-8", "ignore")
    except Exception:
        ch = ""
    if ch and ch.isprintable():
        return ("CHAR", ch)
    return None


def virtual_keyboard(headline, password=False, initial=""):
    """Full-screen on-screen keyboard drawn directly on the console.
    Navigate with arrow keys / D-pad, select with Enter (A), cancel with Esc (B).
    Printable characters typed on a real keyboard are also accepted.
    Returns the entered string, or None if cancelled."""
    value = initial or ""
    page = "abc"
    shift = False
    sel_r = 0
    sel_c = 0
    try:
        fd = os.open(CONSOLE, os.O_RDWR)
    except OSError:
        return _keyboard_prompt(APP_NAME, headline, password, value)
    old_attr = None
    try:
        old_attr = termios.tcgetattr(fd)
        new_attr = termios.tcgetattr(fd)
        new_attr[3] &= ~(termios.ECHO | termios.ICANON)
        new_attr[6][termios.VMIN] = 1
        new_attr[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, new_attr)

        def layout():
            return KEY_SYM if page == "sym" else KEY_ABC

        def label_for(tok):
            if len(tok) == 1:
                if page == "abc" and shift and tok.isalpha():
                    return tok.upper()
                return tok
            return KEY_LABELS.get(tok, tok)

        def draw():
            cols, rows = _console_size(fd)
            lines = []
            title = f"{APP_NAME} - {headline}"
            if len(title) > cols - 2:
                title = title[: cols - 3] + "..."
            lines.append("\x1b[1;33m" + title.center(cols) + "\x1b[0m")
            shown = ("*" * len(value)) if password else value
            maxv = max(10, cols - 12)
            if len(shown) > maxv:
                shown = "..." + shown[-(maxv - 3):]
            if not shown:
                shown = "(empty)"
            lines.append(("Value: " + shown).ljust(cols)[:cols])
            lines.append("")
            grid = layout()
            for r, row in enumerate(grid):
                labels = [label_for(t) for t in row]
                cell_w = max(len(l) for l in labels) + 2
                cells = []
                for c, lab in enumerate(labels):
                    cell = " " + lab.center(cell_w - 1)
                    if r == sel_r and c == sel_c:
                        cell = "\x1b[1;30;43m" + cell + "\x1b[0m"
                    else:
                        cell = "\x1b[1;37;44m" + cell + "\x1b[0m"
                    cells.append(cell)
                rowstr = " ".join(cells)
                pad = max(0, (cols - (len(rowstr) - 9 * len(row))) // 2)
                lines.append(" " * pad + rowstr)
            lines.append("")
            mode = "SYM" if page == "sym" else ("ABC" if shift else "abc")
            hint1 = f"Mode: {mode}   Space = add a space"
            hint2 = "Arrows: move   Enter/A: select   Esc/B: cancel"
            lines.append("\x1b[2m" + hint1.center(cols)[:cols] + "\x1b[0m")
            lines.append("\x1b[2m" + hint2.center(cols)[:cols] + "\x1b[0m")
            start = max(0, (rows - len(lines)) // 2)
            out = "\x1b[2J\x1b[H\x1b[?25l" + ("\n" * start) + "\n".join(lines) + "\x1b[0m"
            os.write(fd, out.encode("utf-8", "replace"))

        while True:
            grid = layout()
            # keep cursor valid if layout changed
            sel_r = max(0, min(sel_r, len(grid) - 1))
            sel_c = max(0, min(sel_c, len(grid[sel_r]) - 1))
            draw()
            key = _read_key(fd)
            if key is None:
                continue
            kind, val = key
            if kind == "UP":
                sel_r = (sel_r - 1) % len(grid)
                sel_c = min(sel_c, len(grid[sel_r]) - 1)
            elif kind == "DOWN":
                sel_r = (sel_r + 1) % len(grid)
                sel_c = min(sel_c, len(grid[sel_r]) - 1)
            elif kind == "LEFT":
                row = grid[sel_r]
                sel_c = (sel_c - 1) % len(row)
            elif kind == "RIGHT":
                row = grid[sel_r]
                sel_c = (sel_c + 1) % len(row)
            elif kind == "BACKSPACE":
                value = value[:-1]
            elif kind == "ESC":
                return None
            elif kind == "CHAR":
                value += val
            elif kind == "ENTER":
                tok = grid[sel_r][sel_c]
                if len(tok) == 1:
                    if shift and tok.isalpha():
                        value += tok.upper()
                        shift = False
                    else:
                        value += tok
                elif tok in ("http://", "https://"):
                    value += tok
                elif tok == "SHIFT":
                    shift = not shift
                elif tok == "SPACE":
                    value += " "
                elif tok == "DEL":
                    value = value[:-1]
                elif tok == "SYM":
                    page = "sym"
                    sel_r = 0
                    sel_c = 0
                elif tok == "ABC":
                    page = "abc"
                    sel_r = 0
                    sel_c = 0
                elif tok == "OK":
                    return value
                elif tok == "ESC":
                    return None
    finally:
        try:
            os.write(fd, b"\x1b[0m\x1b[?25h\x1b[2J\x1b[H")
        except OSError:
            pass
        if old_attr is not None:
            try:
                termios.tcsetattr(fd, termios.TCSANOW, old_attr)
            except Exception:
                pass
        try:
            os.close(fd)
        except OSError:
            pass


def prompt_text(title, text, password=False, initial=""):
    """Prompt for a string. On a desktop terminal with ROMM_SYNC_KEYBOARD_FIRST=1
    uses a normal input box; otherwise draws the on-screen grid keyboard."""
    value = initial or ""
    if KEYBOARD_FIRST:
        while True:
            new = _keyboard_prompt(title, text, password, value)
            if new is None:
                return None
            if new.strip() or not password:
                return new
    return virtual_keyboard(text, password=password, initial=value)

def make_gauge(title, text):
    con = _open_console()
    p = subprocess.Popen(
        ["dialog", "--title", title, "--gauge", text, "0", "0", "0"],
        stdin=subprocess.PIPE,
        stdout=con,
        stderr=subprocess.DEVNULL,
    )
    return p, con


def gauge_update(p, percent):
    try:
        p.stdin.write(f"{max(0, min(100, int(percent)))}\n".encode())
        p.stdin.flush()
    except Exception:
        pass


def gauge_close(p, con):
    try:
        p.stdin.close()
    except Exception:
        pass
    try:
        p.wait()
    except Exception:
        pass
    try:
        con.close()
    except Exception:
        pass


def run_with_progress(title, text, fn):
    """Run fn() in a worker thread while showing a pulsing gauge, then return
    its result (or re-raise its exception)."""
    box = {}

    def worker():
        try:
            box["value"] = fn()
        except BaseException as e:  # noqa: BLE001 - re-raised in caller thread
            box["error"] = e

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    p, con = make_gauge(title, text)
    try:
        pct = 5
        direction = 1
        last = 0.0
        while t.is_alive():
            now = time.monotonic()
            if now - last >= 0.15:
                gauge_update(p, pct)
                pct += direction * 5
                if pct >= 90:
                    direction = -1
                elif pct <= 5:
                    direction = 1
                last = now
            time.sleep(0.05)
        gauge_update(p, 100)
    finally:
        gauge_close(p, con)
    if "error" in box:
        raise box["error"]
    return box.get("value")


def fmt_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} GB"


# --------------------------------------------------------------------------
# Logging (no credentials, ever)
# --------------------------------------------------------------------------
def log(msg):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except Exception:
        pass


# --------------------------------------------------------------------------
# RomM API client (HTTP Basic; credentials live only in this process)
# --------------------------------------------------------------------------
class ApiError(Exception):
    pass


class AuthError(ApiError):
    pass


class RomMClient:
    def __init__(self, base_url, username, password):
        url = base_url.strip()
        if not url.startswith(("http://", "https://")):
            url = "http://" + url
        url = url.rstrip("/")
        if url.endswith("/api"):
            url = url[:-4]
        self.base = url
        self._auth = "Basic " + base64.b64encode(
            f"{username}:{password}".encode("utf-8")
        ).decode("ascii")
        self.ssl_ctx = None

    def _opener(self, insecure=False):
        if insecure:
            ctx = ssl._create_unverified_context()
        else:
            ctx = ssl.create_default_context()
            ctx.load_verify_locations(cafile="/etc/ssl/cacert.pem") if os.path.exists("/etc/ssl/cacert.pem") else None
        return urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ctx)
        )

    def _request(self, path, params=None, headers=None, method="GET"):
        url = path if path.startswith(("http://", "https://")) else self.base + path
        if params:
            sep = "&" if "?" in url else "?"
            url += sep + urllib.parse.urlencode(params, doseq=True)
        hdrs = {"User-Agent": "AmberELEC-RomM-Sync/1.0"}
        # Only send credentials to the RomM origin.
        if urllib.parse.urlparse(url).netloc == urllib.parse.urlparse(self.base).netloc:
            hdrs["Authorization"] = self._auth
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, headers=hdrs, method=method)
        for insecure_attempt in (False, True):
            try:
                opener = self._opener(insecure=insecure_attempt)
                return opener.open(req, timeout=25)
            except ssl.SSLCertVerificationError:
                if insecure_attempt:
                    raise
                continue
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    raise AuthError(f"HTTP {e.code}") from e
                raise ApiError(f"HTTP {e.code}: {e.reason}") from e
            except urllib.error.URLError as e:
                reason = getattr(e, "reason", e)
                if isinstance(reason, ssl.SSLCertVerificationError) and not insecure_attempt:
                    continue
                raise ApiError(f"Cannot reach RomM: {reason}") from e
        raise ApiError("TLS connection failed")

    def get_json(self, path, params=None):
        resp = self._request(path, params=params)
        with resp:
            data = resp.read()
        try:
            return json.loads(data.decode("utf-8"))
        except Exception as e:
            raise ApiError(f"Bad JSON from {path}: {e}") from e

    def open_stream(self, path_or_url, params=None):
        return self._request(path_or_url, params=params)


def list_collections(client):
    """Returns menu entries: list of dicts {kind, id, label, count}."""
    entries = []
    # Favourites pseudo-collection
    try:
        fav_count = None
        try:
            r = client.get_json("/api/roms", {"favorite": "true", "limit": 1, "with_total": "true"})
            fav_count = r.get("total")
        except ApiError:
            pass
        if fav_count is None:
            try:
                r = client.get_json("/api/roms", {"favorite": "true", "limit": 1})
                fav_count = r.get("total")
            except ApiError:
                fav_count = None
        entries.append({
            "kind": "fav", "id": None, "label": "\u2605 Favourites", "count": fav_count
        })
    except ApiError:
        pass
    # Normal collections
    try:
        cols = client.get_json("/api/collections")
        if isinstance(cols, list):
            for c in sorted(cols, key=lambda x: (x.get("name") or "").lower()):
                if not c.get("rom_count"):
                    continue
                entries.append({
                    "kind": "collection", "id": c.get("id"),
                    "label": c.get("name") or f"Collection {c.get('id')}",
                    "count": c.get("rom_count"),
                })
    except AuthError:
        raise
    except ApiError as e:
        log(f"collections error: {e}")
    # Smart collections
    try:
        cols = client.get_json("/api/collections/smart")
        if isinstance(cols, list):
            for c in sorted(cols, key=lambda x: (x.get("name") or "").lower()):
                if not c.get("rom_count"):
                    continue
                entries.append({
                    "kind": "smart", "id": c.get("id"),
                    "label": "Smart: " + (c.get("name") or str(c.get("id"))),
                    "count": c.get("rom_count"),
                })
    except AuthError:
        raise
    except ApiError:
        pass
    # Virtual collections (newer RomM)
    try:
        cols = client.get_json("/api/collections/virtual", {"type": "all"})
        if isinstance(cols, list):
            for c in sorted(cols, key=lambda x: ((x.get("type") or ""), (x.get("name") or "").lower())):
                if not c.get("rom_count"):
                    continue
                ctype = c.get("type") or "virtual"
                entries.append({
                    "kind": "virtual", "id": c.get("id"),
                    "label": f"{ctype.capitalize()}: {c.get('name')}",
                    "count": c.get("rom_count"),
                })
    except (AuthError,):
        raise
    except ApiError:
        pass
    return entries


def fetch_roms(client, entry):
    params = {"limit": 250, "offset": 0, "with_total": "true"}
    if entry["kind"] == "fav":
        params["favorite"] = "true"
    elif entry["kind"] == "collection":
        params["collection_id"] = entry["id"]
    elif entry["kind"] == "smart":
        params["smart_collection_id"] = entry["id"]
    elif entry["kind"] == "virtual":
        params["virtual_collection_id"] = entry["id"]
    items = []
    offset = 0
    while True:
        params["offset"] = offset
        try:
            r = client.get_json("/api/roms", params)
        except AuthError:
            raise
        except ApiError as e:
            raise ApiError(str(e))
        batch = r.get("items", []) if isinstance(r, dict) else []
        items.extend(batch)
        total = r.get("total") if isinstance(r, dict) else None
        if not batch or len(batch) < params["limit"]:
            break
        if total is not None and len(items) >= total:
            break
        offset += params["limit"]
        if offset > 20000:
            break
    return items


# --------------------------------------------------------------------------
# Platform / path mapping and state
# --------------------------------------------------------------------------
def normalize_slug(s):
    return (s or "").strip().lower().replace("_", "-")


def map_system(rom):
    candidates = []
    for k in ("platform_fs_slug", "platform_slug", "platform_display_name"):
        v = rom.get(k)
        if v:
            candidates.append(normalize_slug(v))
    for slug in candidates:
        if slug in UNSUPPORTED_HINTS:
            return None
        if slug in PLATFORM_ALIASES:
            return PLATFORM_ALIASES[slug]
        if slug in VALID_SYSTEMS:
            return slug
        # try without separators
        compact = slug.replace("-", "")
        if compact in PLATFORM_ALIASES:
            return PLATFORM_ALIASES[compact]
        if compact in VALID_SYSTEMS:
            return compact
    return None


def rom_display_name(rom):
    return rom.get("name") or rom.get("fs_name_no_ext") or rom.get("fs_name") or f"ROM {rom.get('id')}"


def rom_fs_name(rom):
    name = rom.get("fs_name")
    if name:
        return name
    base = rom.get("fs_name_no_ext") or rom.get("name") or f"rom_{rom.get('id')}"
    ext = rom.get("fs_extension") or ""
    if ext and not ext.startswith("."):
        ext = "." + ext
    return base + ext


def rom_size(rom):
    size = rom.get("fs_size_bytes") or 0
    if not size:
        files = rom.get("files") or []
        size = sum((f.get("file_size_bytes") or 0) for f in files if isinstance(f, dict))
    return int(size or 0)


def load_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            st = json.load(f)
        if isinstance(st, dict) and isinstance(st.get("roms"), dict):
            return st
    except Exception:
        pass
    return {"roms": {}}


def save_state(state):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE_FILE)


def free_bytes(path):
    try:
        st = os.statvfs(path)
        return st.f_bavail * st.f_frsize
    except OSError:
        return 0


def is_installed(state, rom, sysdir, fs_name):
    entry = state["roms"].get(str(rom.get("id")))
    if entry and entry.get("files"):
        if all(os.path.exists(os.path.join(ROMS_DIR, entry.get("system", ""), rel)) for rel in entry["files"]):
            return True
    # Fall back to checking obvious target paths (for games placed by hand).
    p = os.path.join(sysdir, os.path.basename(fs_name))
    if os.path.exists(p):
        return True
    for f in rom.get("files") or []:
        if isinstance(f, dict) and f.get("file_name"):
            if os.path.exists(os.path.join(sysdir, f["file_name"])):
                return True
    return False


# --------------------------------------------------------------------------
# Gamelist.xml + artwork
# --------------------------------------------------------------------------
def _meta_list(val):
    if not val:
        return ""
    out = []
    for item in val:
        if isinstance(item, dict):
            out.append(str(item.get("name") or item.get("slug") or ""))
        else:
            out.append(str(item))
    return ", ".join(x for x in out if x)


def _release_str(val):
    try:
        if val is None:
            return ""
        if isinstance(val, (int, float)):
            ts = int(val)
            if ts > 10 ** 12:
                ts //= 1000
            return time.strftime("%Y%m%dT%H%M%S", time.gmtime(ts))
        s = str(val).strip()
        if s.isdigit():
            return _release_str(int(s))
        # ISO date/datetime
        s2 = s.replace("-", "").replace(":", "").replace(" ", "T")
        if len(s2) >= 8 and s2[:8].isdigit():
            if "T" not in s2:
                s2 += "T000000"
            if len(s2) < 15:
                s2 = s2[:8] + "T000000"
            return s2[:15]
    except Exception:
        pass
    return ""


def update_gamelist(sysdir, path_name, rom, image_rel):
    gl_path = os.path.join(sysdir, "gamelist.xml")
    xml = ""
    if os.path.exists(gl_path):
        try:
            with open(gl_path, "r", encoding="utf-8", errors="replace") as f:
                xml = f.read()
        except Exception:
            xml = ""
    if not xml.strip():
        xml = '<?xml version="1.0"?>\n<gameList>\n</gameList>\n'

    md = rom.get("metadatum") or {}
    fields = []
    def add(tag, val):
        if val:
            fields.append(f"\t\t<{tag}>{xml_escape(str(val))}</{tag}>")
    add("path", f"./{path_name}")
    add("name", rom_display_name(rom))
    add("desc", rom.get("summary") or "")
    rating = md.get("average_rating")
    try:
        if rating is not None:
            r = float(rating)
            if r > 1.0:
                r /= 100.0
            r = max(0.0, min(1.0, r))
            if r > 0:
                fields.append(f"\t\t<rating>{r:.2f}</rating>")
    except Exception:
        pass
    add("releasedate", _release_str(md.get("first_release_date")))
    add("developer", _meta_list(md.get("developers") or md.get("companies")))
    add("publisher", _meta_list(md.get("publishers")))
    add("genre", _meta_list(md.get("genres")))
    if image_rel:
        add("image", image_rel)
        add("thumbnail", image_rel)
    block = "\t<game>\n" + "\n".join(fields) + "\n\t</game>\n"

    # Replace existing entry for the same path, or append.
    needle = f"<path>./{xml_escape(path_name)}</path>"
    import re as _re
    pattern = _re.compile(r"[ \t]*<game>(?:(?!</game>).)*?" + _re.escape(needle) + r"(?:(?!</game>).)*?</game>\s*", _re.S)
    if pattern.search(xml):
        xml = pattern.sub(lambda m: block, xml, count=1)
    else:
        idx = xml.rfind("</gameList>")
        if idx == -1:
            xml = xml.rstrip() + "\n<gameList>\n</gameList>\n"
            idx = xml.rfind("</gameList>")
        xml = xml[:idx] + block + xml[idx:]
    with open(gl_path, "w", encoding="utf-8") as f:
        f.write(xml)


def remove_gamelist_entry(sysdir, path_names):
    gl_path = os.path.join(sysdir, "gamelist.xml")
    if not os.path.exists(gl_path):
        return
    try:
        with open(gl_path, "r", encoding="utf-8", errors="replace") as f:
            xml = f.read()
    except Exception:
        return
    import re as _re
    for name in path_names:
        needle = r"<path>\./" + _re.escape(xml_escape(name)) + r"</path>"
        pattern = _re.compile(r"[ \t]*<game>(?:(?!</game>).)*?" + needle + r"(?:(?!</game>).)*?</game>\s*", _re.S)
        xml = pattern.sub("", xml)
    try:
        with open(gl_path, "w", encoding="utf-8") as f:
            f.write(xml)
    except Exception:
        pass


def safe_image_basename(fs_name):
    base = os.path.splitext(os.path.basename(fs_name))[0]
    base = "".join(ch if ch.isalnum() or ch in " -_()." else "_" for ch in base).strip() or "rom"
    return base[:80]


def download_artwork(client, rom, sysdir, fs_name):
    src = rom.get("path_cover_large") or rom.get("path_cover_small") or rom.get("url_cover")
    if not src:
        return None
    # RomM cover URLs can contain spaces in the ?ts= query (e.g. "2026-12-07 11:48:52").
    src = urllib.parse.quote(src, safe="/:?&=%+~#;,@!$'()*[]-._")
    try:
        resp = client.open_stream(src)
        with resp:
            data = resp.read()
            ctype = (resp.headers.get("Content-Type") or "").lower()
            final_url = resp.geturl()
        if not data or len(data) < 100:
            return None
        ext = ".png"
        if "jpeg" in ctype or "jpg" in ctype or final_url.lower().split("?")[0].endswith((".jpg", ".jpeg")):
            ext = ".jpg"
        elif "webp" in ctype:
            ext = ".webp"
        img_dir = os.path.join(sysdir, "images")
        os.makedirs(img_dir, exist_ok=True)
        fname = safe_image_basename(fs_name) + "-image" + ext
        with open(os.path.join(img_dir, fname), "wb") as f:
            f.write(data)
        return f"./images/{fname}"
    except Exception as e:
        log(f"artwork failed rom {rom.get('id')}: {e}")
        return None


# --------------------------------------------------------------------------
# Download + extract
# --------------------------------------------------------------------------
def _flatten_single_dir(sysdir, extracted):
    """If every extracted file sits under one top-level directory, move its
    contents up so EmulationStation sees the ROMs directly."""
    tops = set()
    for rel in extracted:
        parts = rel.replace("\\", "/").split("/")
        if len(parts) == 1:
            return extracted  # there are top-level files already
        tops.add(parts[0])
    if len(tops) != 1:
        return extracted
    top = next(iter(tops))
    topdir = os.path.join(sysdir, top)
    if not os.path.isdir(topdir):
        return extracted
    for root, _dirs, files in os.walk(topdir):
        for fn in files:
            src = os.path.join(root, fn)
            rel = os.path.relpath(src, topdir)
            dest = os.path.join(sysdir, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if os.path.exists(dest):
                os.remove(dest)
            shutil.move(src, dest)
    shutil.rmtree(topdir, ignore_errors=True)
    return [rel[len(top) + 1:] if rel.startswith(top + "/") else rel for rel in extracted]


def download_and_install(client, rom, sys_name, state, progress_title):
    rom_id = rom.get("id")
    fs_name = rom_fs_name(rom)
    sysdir = os.path.join(ROMS_DIR, sys_name)
    os.makedirs(sysdir, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)
    tmp_path = os.path.join(TMP_DIR, f"rom-{rom_id}.part")
    content_name = urllib.parse.quote(fs_name, safe="")
    path = f"/api/roms/{rom_id}/content/{content_name}"

    p, con = make_gauge(APP_NAME, progress_title)
    last_err = None
    expected = rom_size(rom)
    for attempt in range(3):
        try:
            if attempt:
                gauge_update(p, 0)
                time.sleep(1.5)
            resp = client.open_stream(path)
            with resp:
                clen = resp.headers.get("Content-Length")
                if clen and clen.isdigit():
                    expected = max(expected, int(clen))
                got = 0
                last_pct = -1
                with open(tmp_path, "wb") as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        got += len(chunk)
                        # guard against overfilling the card
                        if got % (1024 * 1024) < 65536:
                            if free_bytes(sysdir) < 4 * 1024 * 1024:
                                raise ApiError("Card is full")
                        if expected > 0:
                            pct = min(99, int(got * 100 / expected))
                            if pct != last_pct:
                                gauge_update(p, pct)
                                last_pct = pct
                        else:
                            # unknown size: animate with a moving pattern capped at 95
                            pct = min(95, int((got % (32 * 1024 * 1024)) * 100 / (32 * 1024 * 1024)))
                            if pct != last_pct:
                                gauge_update(p, pct)
                                last_pct = pct
            gauge_update(p, 100)
            last_err = None
            break
        except Exception as e:
            last_err = e
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            if isinstance(e, AuthError):
                break
            log(f"download attempt {attempt + 1} failed rom {rom_id}: {e}")
    if last_err is not None:
        gauge_close(p, con)
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise last_err
    gauge_close(p, con)

    def finish():
        if not os.path.exists(tmp_path) or os.path.getsize(tmp_path) == 0:
            raise ApiError("Empty download")

        # Was it a zip (multi-file game)?
        is_zip = False
        try:
            with open(tmp_path, "rb") as f:
                head = f.read(4)
            is_zip = head[:2] == b"PK"
        except Exception:
            pass

        files_rel = []
        if is_zip:
            extracted = []
            with zipfile.ZipFile(tmp_path) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    name = info.filename.replace("\\", "/")
                    if name.startswith("/") or ".." in name.split("/"):
                        continue
                    dest = os.path.join(sysdir, name)
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    with zf.open(info) as src_f, open(dest, "wb") as dst_f:
                        shutil.copyfileobj(src_f, dst_f)
                    extracted.append(name)
            os.remove(tmp_path)
            extracted = _flatten_single_dir(sysdir, extracted)
            files_rel = extracted
        else:
            bname = os.path.basename(fs_name) or f"rom-{rom_id}"
            dest = os.path.join(sysdir, bname)
            if os.path.exists(dest):
                os.remove(dest)
            shutil.move(tmp_path, dest)
            files_rel = [bname]

        # Pick a sensible primary path for EmulationStation/gamelist.xml.
        primary = None
        ext_pref = (".cue", ".m3u", ".gdi", ".chd", ".scummvm", ".iso", ".ecwolf", ".doom")
        for rel in files_rel:
            if rel.lower().endswith(ext_pref):
                primary = rel
                break
        if primary is None:
            if os.path.exists(os.path.join(sysdir, os.path.basename(fs_name))):
                primary = os.path.basename(fs_name)
            elif files_rel:
                primary = files_rel[0]
            else:
                primary = fs_name

        image_rel = download_artwork(client, rom, sysdir, fs_name)
        try:
            update_gamelist(sysdir, primary, rom, image_rel)
        except Exception as e:
            log(f"gamelist update failed rom {rom_id}: {e}")
        return files_rel, primary, image_rel

    files_rel, primary, image_rel = run_with_progress(
        APP_NAME,
        f"Installing / fetching artwork:\n{rom_display_name(rom)}",
        finish,
    )

    state["roms"][str(rom_id)] = {
        "system": sys_name,
        "name": rom_display_name(rom),
        "files": files_rel,
        "primary": primary,
        "image": image_rel,
        "size": rom_size(rom),
        "installed_at": int(time.time()),
    }
    save_state(state)
    return files_rel


def remove_installed(state, rom_id):
    entry = state["roms"].get(str(rom_id))
    if not entry:
        return
    sys_name = entry.get("system") or ""
    sysdir = os.path.join(ROMS_DIR, sys_name)
    # Only ever delete files inside /storage/roms/<system>.
    base_real = os.path.realpath(ROMS_DIR)
    for rel in entry.get("files") or []:
        if rel.startswith("/") or ".." in rel.split("/"):
            continue
        p = os.path.realpath(os.path.join(sysdir, rel))
        if p.startswith(base_real + os.sep) and os.path.isfile(p):
            try:
                os.remove(p)
            except OSError:
                pass
    img = entry.get("image")
    if img:
        p = os.path.realpath(os.path.join(ROMS_DIR, sys_name, img.lstrip("./")))
        if p.startswith(base_real + os.sep) and os.path.isfile(p):
            try:
                os.remove(p)
            except OSError:
                pass
    remove_gamelist_entry(sysdir, [entry.get("primary") or "", os.path.basename(rom_fs_name({"fs_name": entry.get("primary")}))])
    state["roms"].pop(str(rom_id), None)
    save_state(state)


# --------------------------------------------------------------------------
# Connection screen (URL, username, password — held in memory only, never saved)
# --------------------------------------------------------------------------
def load_login():
    """Load remembered URL/username/password (written only after a successful
    connection). Returns (url, username, password)."""
    try:
        with open(LOGIN_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            return (str(d.get("url") or ""), str(d.get("username") or ""), str(d.get("password") or ""))
    except Exception:
        pass
    return ("", "", "")


def save_login(url, username, password):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = LOGIN_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"url": url, "username": username, "password": password}, f)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, LOGIN_FILE)
    except Exception as e:
        log(f"save login failed: {e}")


def clear_login():
    try:
        os.remove(LOGIN_FILE)
    except OSError:
        pass


def connection_screen():
    """Show the connect menu until a successful login or Exit. Returns a
    RomMClient or None."""
    url, username, password = load_login()

    while True:
        shown_url = url or "(not set)"
        shown_user = username or "(not set)"
        shown_pass = ("*" * min(len(password), 16)) if password else "(not set)"
        text = (
            "Connection settings\n\n"
            f"URL      : {shown_url}\n"
            f"Username : {shown_user}\n"
            f"Password : {shown_pass}\n\n"
            "Details are remembered after a successful connection."
        )
        items = [
            ("url", "Set server URL"),
            ("user", "Set username"),
            ("pass", "Set password"),
            ("clear", "Clear login details"),
            ("connect", "Connect"),
            ("exit", "Exit"),
        ]
        choice = menu(APP_NAME, text, items, menu_height=6)
        if choice is None or choice == "exit":
            return None
        if choice == "clear":
            clear_login()
            url, username, password = "", "", ""
            msgbox(APP_NAME, "Saved login details cleared.")
            continue
        if choice == "url":
            new = prompt_text(APP_NAME, "RomM server URL\n(e.g. http://192.168.1.50:8080 or https://romm.example.com)")
            if new is not None:
                new = new.strip()
                if new and not new.startswith(("http://", "https://")):
                    new = "http://" + new
                url = new.rstrip("/")
            continue
        if choice == "user":
            new = prompt_text(APP_NAME, "RomM username")
            if new is not None:
                username = new.strip()
            continue
        if choice == "pass":
            new = prompt_text(APP_NAME, "RomM password", password=True)
            if new is not None:
                password = new
            continue
        if choice == "connect":
            if not url:
                errbox(APP_NAME, "Set the server URL first.")
                continue
            if not username:
                errbox(APP_NAME, "Set the username first.")
                continue
            if not password:
                errbox(APP_NAME, "Set the password first.")
                continue
            client = RomMClient(url, username, password)
            try:
                run_with_progress(
                    APP_NAME,
                    f"Connecting to\n{url} ...",
                    lambda: client.get_json("/api/collections", {"_": str(int(time.time()))}),
                )
                save_login(url, username, password)
                return client
            except AuthError:
                errbox(APP_NAME, "Login failed.\n\nCheck the URL, username and password.")
            except ApiError as e:
                errbox(APP_NAME, f"Connection failed:\n{e}\n\nServer: {url}")


def sync_selected(client, entry):
    """Run the whole sync flow for one chosen collection. Returns when done or
    when the user backs out, so the caller can show the collection list again."""
    try:
        roms = run_with_progress(
            APP_NAME,
            f"Loading '{entry['label']}'...",
            lambda: fetch_roms(client, entry),
        )
    except ApiError as e:
        errbox(APP_NAME, f"Could not load collection:\n{e}")
        return

    state = load_state()

    supported = []
    skipped_platform = 0
    skipped_missing = 0
    for r in roms:
        if r.get("missing_from_fs") is True or r.get("has_file_on_disk") is False:
            skipped_missing += 1
            continue
        sysname = map_system(r)
        if not sysname:
            skipped_platform += 1
            continue
        supported.append((r, sysname))

    if not supported:
        msg = "Nothing in this collection can be played on the RG351P."
        if skipped_platform:
            msg += f"\n\nSkipped {skipped_platform} game(s) for unsupported systems."
        if skipped_missing:
            msg += f"\nSkipped {skipped_missing} game(s) with no file on the RomM server."
        errbox(APP_NAME, msg)
        return

    supported.sort(key=lambda t: (t[1], rom_display_name(t[0]).lower()))

    # Build checklist
    selected = set()
    for r, sysname in supported:
        if is_installed(state, r, os.path.join(ROMS_DIR, sysname), rom_fs_name(r)):
            selected.add(str(r.get("id")))

    first_pass = True
    while True:
        free = free_bytes(ROMS_DIR)
        usable = max(0, free - 32 * 1024 * 1024)  # keep a small safety margin
        items = []
        info_lines = []
        for r, sysname in supported:
            rid = str(r.get("id"))
            fs_name = rom_fs_name(r)
            inst = is_installed(state, r, os.path.join(ROMS_DIR, sysname), fs_name)
            size = rom_size(r)
            taglabel = f"[{sysname}] {rom_display_name(r)}"
            if inst:
                taglabel += " (installed)"
            elif size:
                taglabel += f" ({fmt_size(size)})"
            items.append((rid, taglabel, (rid in selected)))
            if rid in selected and not inst:
                info_lines.append((rid, size, rom_display_name(r), sysname))
        need = sum(x[1] for x in info_lines)
        if first_pass:
            # Pre-check as many new games as fit, in list order, leaving installed checked.
            running = 0
            new_selected = set()
            for r, sysname in supported:
                rid = str(r.get("id"))
                fs_name = rom_fs_name(r)
                inst = is_installed(state, r, os.path.join(ROMS_DIR, sysname), fs_name)
                if inst:
                    new_selected.add(rid)
                    continue
                sz = rom_size(r)
                if running + sz <= usable:
                    new_selected.add(rid)
                    running += sz
            selected = new_selected
            first_pass = False
            continue  # rebuild item labels with correct checks

        text = (
            f"Collection: {entry['label']}\n"
            f"Free space: {fmt_size(free)}   |   Selected to download: {fmt_size(need)}\n"
            f"Checked = sync/keep on card.  Uncheck games you do not want."
        )
        tags = checklist(APP_NAME, text, items, menu_height=10)
        if tags is None:
            return
        selected = set(tags)
        need = 0
        for r, sysname in supported:
            rid = str(r.get("id"))
            if rid in selected and not is_installed(state, r, os.path.join(ROMS_DIR, sysname), rom_fs_name(r)):
                need += rom_size(r)
        if need > usable:
            errbox(
                APP_NAME,
                f"Not enough space.\n\nSelected: {fmt_size(need)}\nFree: {fmt_size(free)}\n\n"
                f"Uncheck a few games to continue.",
            )
            first_pass = False
            continue
        break

    to_install = []
    for r, sysname in supported:
        rid = str(r.get("id"))
        if rid in selected and not is_installed(state, r, os.path.join(ROMS_DIR, sysname), rom_fs_name(r)):
            to_install.append((r, sysname))
    to_keep_ids = set(str(r.get("id")) for r, _s in supported) & selected
    installed_not_selected = [
        (rid, ent) for rid, ent in state["roms"].items()
        if rid not in selected and rid not in to_keep_ids and map_system({"platform_fs_slug": ent.get("system")}) is not None
    ]
    # Only consider tracked entries whose system belongs to this collection's supported systems.
    coll_systems = set(s for _r, s in supported)
    removable = [(rid, ent) for rid, ent in installed_not_selected if ent.get("system") in coll_systems]

    mirror = False
    if removable:
        names = ", ".join(ent.get("name") or rid for rid, ent in removable[:4])
        if len(removable) > 4:
            names += ", ..."
        mirror = yesno(
            APP_NAME,
            f"Remove {len(removable)} installed game(s) from this collection that you unchecked?\n\n"
            f"{names}\n\nChoose No to keep them on the card.",
            default_no=True,
        )

    if not to_install and not (mirror and removable):
        extra = []
        if skipped_platform:
            extra.append(f"{skipped_platform} skipped for unsupported systems")
        if skipped_missing:
            extra.append(f"{skipped_missing} skipped (no file on server)")
        msgbox(APP_NAME, "Card is already up to date for this collection." + ("\n\n" + "; ".join(extra) if extra else ""))
        return

    summary = f"Download {len(to_install)} game(s) ({fmt_size(need)})"
    if mirror:
        summary += f"\nRemove {len(removable)} unselected game(s)"
    if not yesno(APP_NAME, summary + "\n\nContinue?", default_no=False):
        return

    ok = 0
    failed = []
    removed = 0
    for idx, (r, sysname) in enumerate(to_install, 1):
        title = f"{idx}/{len(to_install)}: {rom_display_name(r)}"
        try:
            download_and_install(client, r, sysname, state, title)
            ok += 1
            log(f"installed rom {r.get('id')} -> {sysname}")
        except Exception as e:
            failed.append(f"{rom_display_name(r)}: {e}")
            log(f"FAILED rom {r.get('id')}: {e}")
            # Make sure a partial download is not left behind.
            try:
                os.remove(os.path.join(TMP_DIR, f"rom-{r.get('id')}.part"))
            except OSError:
                pass

    if mirror:
        for rid, ent in removable:
            try:
                remove_installed(state, rid)
                removed += 1
            except Exception as e:
                log(f"remove failed {rid}: {e}")

    msg = f"Sync complete.\n\nDownloaded: {ok}"
    if removed:
        msg += f"\nRemoved: {removed}"
    if skipped_platform:
        msg += f"\nSkipped (unsupported system): {skipped_platform}"
    if skipped_missing:
        msg += f"\nSkipped (no file on server): {skipped_missing}"
    if failed:
        msg += "\n\nFailed:\n" + "\n".join(failed[:6])
        if len(failed) > 6:
            msg += f"\n...and {len(failed) - 6} more (see romm-sync.log)"
    msgbox(APP_NAME, msg)
    return



def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)
    try:
        os.chmod(TMP_DIR, 0o700)
    except OSError:
        pass
    log("launch")

    if not os.path.isdir(ROMS_DIR):
        errbox(APP_NAME, f"Games folder not found:\n{ROMS_DIR}")
        return 1

    while True:
        client = connection_screen()
        if client is None:
            return 0

        try:
            entries = run_with_progress(
                APP_NAME, "Loading collections...", lambda: list_collections(client)
            )
        except ApiError as e:
            errbox(APP_NAME, str(e))
            continue
        if not entries:
            errbox(APP_NAME, "No collections found in RomM.")
            continue

        while True:
            items = []
            for i, e in enumerate(entries):
                count = f" ({e['count']})" if e.get("count") is not None else ""
                items.append((f"m{i}", e["label"] + count))
            items.append(("exit", "Exit"))
            tag = menu(
                APP_NAME,
                "Pick a collection to sync to the handheld:",
                items,
                menu_height=10,
            )
            if tag == "exit":
                return 0
            if tag is None or not tag.startswith("m"):
                break  # back to the connection screen
            entry = entries[int(tag[1:])]
            sync_selected(client, entry)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(1)
    except Exception as e:
        log(f"fatal: {e!r}")
        try:
            errbox(APP_NAME, f"Unexpected error:\n{e}")
        except Exception:
            pass
        sys.exit(1)
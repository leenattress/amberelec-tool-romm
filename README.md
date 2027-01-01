# RomM Library Sync for AmberELEC

A small **Tools** menu app for [AmberELEC](https://amberelec.org) handhelds (built for the
Anbernic RG351M, should work on other AmberELEC devices) that pulls a chosen
[RomM](https://romm.app) collection onto the SD card and removes it again when you're done.

It is meant for small cards: you pick **one collection** (or **★ Favourites**) on the
handheld, tick the games you want, and it downloads only those within free space.

## Features

- Adds **Tools → RomM Library Sync** to EmulationStation (with its own icon).
- Lists **★ Favourites**, your normal collections, smart collections and virtual
  collections (whatever your RomM version supports) and syncs the one you pick.
- Filters games to systems AmberELEC can actually run, so unsupported favourites are skipped.
- Checklist with installed markers, per-game sizes and free space; pre-selects only what
  fits, and refuses to start if the selection is larger than the free space.
- Downloads into the correct `/storage/roms/<system>/` folder:
  - single-file ROMs are saved as-is;
  - multi-file (folder-based) ROMs arrive as a zip and are extracted, with a single
    enclosing folder flattened so EmulationStation sees the files.
- Fetches the cover art from RomM and writes/updates that system's `gamelist.xml`
  (name, description, rating, release date, developer, publisher, genre, image/thumbnail).
- Optional **mirror**: remove games installed by this tool that are not in the
  unchecked part of the chosen collection (default is to keep them).
- Space-aware streaming download with a progress gauge and a partial-file clean-up on error.
- Never deletes anything it did not install and tracks.

## Security / credentials

- **Remembered login:** URL, username and password are saved in
  `gamedata/romm-sync/login.json` (on the GAMES partition) only after a successful
  connection, so the connection screen is pre-filled next launch. There is no hard-coded
  URL. Use **Clear login details** on the connection screen to delete the file and reset
  the fields. Note this file is plain text on the SD card; choose Clear if that matters.
- Credentials are sent as HTTP Basic auth, never logged, and never passed on the command
  line. `login.json` is in `.gitignore`.
- The tool keeps an `installed.json` with the games it installed (names, files, sizes) so
  it can show "installed" and clean them up.
- If HTTPS certificate verification fails (e.g. a LAN instance with a self-signed cert),
  the request retries once without verification. Prefer a proper certificate where possible.

Because AmberELEC has no on-screen keyboard helper, the URL / username / password fields
open a small full-screen grid keyboard drawn on the console: move with the D-pad/arrows,
select with A/Enter, B/Esc cancels, and SHIFT / SYM pages cover capitals, digits and
symbols. A real keyboard can also type directly.

## Screenshots

Running on an RG351M (in the order the photos were taken):

1. **Tools → RomM Library Sync** in the EmulationStation Tools list.
   <img src="docs/screenshots/01-tools-menu.jpg" width="480" alt="Tools menu with RomM Library Sync selected">

2. **Connection menu** — URL, username, password, Clear login details, Connect, Exit.
   <img src="docs/screenshots/02-connection-menu.jpg" width="480" alt="Connection settings menu">

3. **On-screen grid keyboard** — D-pad moves, Enter selects, with an `http://` / `https://` row and SHIFT/SYM pages.
   <img src="docs/screenshots/03-on-screen-keyboard.jpg" width="480" alt="On-screen grid keyboard">

4. **Collection picker** — Favourites, normal, smart and virtual collections.
   <img src="docs/screenshots/04-collection-list.jpg" width="480" alt="Collection list">

5. **Game checklist** — installed markers, sizes, free space and space guard.
   <img src="docs/screenshots/05-game-checklist.jpg" width="480" alt="Game checklist">

6. **Installing** — extraction and artwork fetch progress.
   <img src="docs/screenshots/06-installing-artwork.jpg" width="480" alt="Installing and fetching artwork">

7. **Sync complete** — summary, then back to the collection list.
   <img src="docs/screenshots/07-sync-complete.jpg" width="480" alt="Sync complete summary">

## Requirements

- AmberELEC on the handheld (developed against the 20230203 RG351P image).
  That image already contains everything used: Python 3.11 (with `ssl`, `urllib`,
  `zipfile`, `xml.etree`), `dialog`, `gptokeyb`, `/dev/console` framebuffer UI.
- RomM reachable from the handheld (LAN or internet), with a normal user account that
  can read collections and ROMs.
- A Linux PC with `python3` and (for installation) root/`sudo` if mounting the card manually.

## Installation

### From a PC with a card reader

The SD card has two relevant partitions:

| Partition | Label | Mount contents |
|---|---|---|
| ext4 | `STORAGE` | `.config/` (including `distribution/modules` and `custom_start.sh`) |
| exFAT | `GAMES` | `gamedata/`, `<system>/`, ... |

Mount both partitions, then run as root:

```bash
sudo ./install.sh /path/to/STORAGE /path/to/GAMES
```

The installer copies the app into `GAMES/gamedata/romm-sync/`, installs the launcher,
icons and Tools `gamelist.xml` entry into `STORAGE/.config/distribution/modules/`, and adds
a hook to `STORAGE/.config/custom_start.sh`. Re-running is safe.

Then `sync`, unmount both partitions, put the card in the handheld and boot.

### Why the boot hook?

AmberELEC's `autostart.sh` runs
`rsync --delete ... /usr/config/distribution/ /storage/.config/distribution/` at every boot,
which removes custom files from `modules/`. `custom_start.sh` is excluded from that sync, so
the hook re-copies the launcher/icons and re-inserts the `gamelist.xml` entry after the rsync.
All app files and state live on the GAMES partition so AmberELEC updates do not remove them.

## Usage

1. Boot the handheld, connect Wi-Fi, open **Tools → RomM Library Sync**.
2. On the connection menu set **server URL**, **username** and **password** (each opens
   the on-screen grid keyboard: D-pad = move, A/Enter = select key, B/Esc = cancel;
   SHIFT = capitals for the next letter, SYM = symbols page, SPACE/DEL/OK keys; the top
   row has `http://` and `https://` shortcuts), then
   choose **Connect**. A progress bar runs while connecting; the details are remembered
   after success and can be wiped with **Clear login details**.
3. Pick **★ Favourites** or a collection.
5. On the checklist, game names show `[system]`, size (if not installed) and `(installed)`.
   Tick/untick games; X toggles. If the selection exceeds free space, the tool asks you to
   uncheck some.
6. If you unchecked games that this tool previously installed from the same collection,
   you're asked whether to remove them from the card (default No).
7. Confirm; downloads show a progress gauge per game, then a summary, and you're
   returned to the collection list to choose another one. The app only exits via
   **Exit** (or closing/cancelling at the connection screen).

Log: `/storage/roms/gamedata/romm-sync/romm-sync.log` (never contains credentials).

## How it works

```
GAMES (/storage/roms)
└── gamedata/romm-sync/
    ├── romm_sync.py          main app (stdlib Python 3.11 only)
    ├── RomM Sync.sh          launcher (env, gptokeyb, python)
    ├── boot-hook.sh          re-adds launcher/icons/gamelist after boot rsync
    ├── update_gamelist.py    idempotent Tools entry insertion
    ├── romm-sync.gptk        controller -> keyboard mapping for gptokeyb
    ├── romm-sync.png         Tools entry image (640x480)
    ├── romm-sync-thumb.png   Tools entry thumbnail (204x204)
    ├── installed.json        games installed by this tool
    ├── login.json            remembered URL/username/password (created on successful connect)
    ├── tmp/                  download staging (cleaned per game)
    └── romm-sync.log

STORAGE (/storage)
└── .config/
    ├── custom_start.sh       calls boot-hook.sh in the "before" case
    └── distribution/modules/
        ├── RomM Sync.sh      launcher copy (recreated each boot)
        ├── gamelist.xml      Tools entry added
        └── downloaded_images/romm-sync*.png
```

### UI

- AmberELEC tool scripts run on the framebuffer `/dev/console`. The app follows the pattern
  of AmberELEC's own `SetTime.sh`: `gptokeyb` maps controller buttons to keys while
  `dialog` draws menus/checklists/gauges on `/dev/console` (dialog's result arrives on stderr,
  which Python reads back).
- `connection_screen()` is the main menu: Set server URL / Set username / Set password /
  Clear login details / Connect / Exit, showing the current values. A successful Connect
  saves them to `login.json`; Clear deletes that file and empties the fields.
- `virtual_keyboard()` draws a compact grid keyboard directly on `/dev/console` with ANSI
  escapes, reads raw keys (including arrow escape sequences from `gptokeyb`), and handles
  navigation, SHIFT/SYM pages, SPACE/DEL/OK/ESC and direct printable-character input.
  With `ROMM_SYNC_KEYBOARD_FIRST=1` (desktop testing) `prompt_text()` instead uses a normal
  `dialog --inputbox/--passwordbox` so you can just type.
- `run_with_progress()` runs network work in a worker thread while a pulsing `dialog --gauge`
  keeps the UI alive (connect, loading collections, loading a collection, install/artwork);
  downloads use a real percentage gauge, with up to 3 attempts on transient errors.

### RomM API usage

- Auth: `Authorization: Basic base64(username:password)` on every request; credentials kept
  in `RomMClient` memory only. The API documentation lists HTTP Basic as a supported mode.
- Collections: `GET /api/collections`, `GET /api/collections/smart`,
  `GET /api/collections/virtual?type=all` (each is optional/ignored if the RomM version
  doesn't support it), plus a Favourites pseudo-collection using `GET /api/roms?favorite=true`.
- ROM listing: `GET /api/roms` with `collection_id=`, `smart_collection_id=`,
  `virtual_collection_id=` or `favorite=true`, paginated with `limit`/`offset`/`with_total`.
- Download: `GET /api/roms/<id>/content/<url-encoded fs_name>` — raw file for single-file
  games, a zip stream for multi-file games. Zip detection is by magic bytes (`PK`).
- Artwork: `path_cover_large`/`path_cover_small` (server-relative, auth sent) or `url_cover`
  (external; credentials are **not** sent to non-RomM origins), saved under
  `<system>/images/<name>-image.<ext>`.
- Platform mapping: a built-in table maps RomM platform slugs (`platform_fs_slug` /
  `platform_slug`) to AmberELEC folder names (e.g. `sms` → `mastersystem`,
  `playstation` → `psx`, `dos` → `pc`), with a whitelist rejection of unsupported systems
  (Switch, PS2, Wii, Xbox, ...).

### Design notes / method

The app was written by first inspecting the actual flashed AmberELEC image (mounted partitions,
extracting the `SYSTEM` squashfs to check available binaries and Python modules), reading
AmberELEC's `es_systems.cfg`, `SetTime.sh`, `cloud_backup.sh` and `autostart.sh` to match its
Tools menu/UI/persistence conventions, then confirming the RomM API against its live OpenAPI
schema, docs and source (collection params, `/content/` zip semantics, relative cover paths)
before writing the code and testing the core with a mock RomM HTTP server.

## Testing

`tests/test_romm_sync.py` runs an in-process mock RomM server and exercises auth rejection,
collection/favourites listing (normal/smart/virtual), pagination, unsupported-platform
filtering, single-file download, multi-file zip download + flatten, artwork + `gamelist.xml`,
state persistence and mirror removal:

```bash
python3 tests/test_romm_sync.py
python3 tests/test_keyboard.py   # PTY test for the on-screen grid keyboard
```

For desktop testing, `ROMM_SYNC_CONSOLE=/dev/tty` makes the UI use the current terminal,
`ROMM_SYNC_KEYBOARD_FIRST=1` replaces the character picker with normal text/password input
boxes, and `ROMM_SYNC_DATA` / `ROMM_SYNC_ROMS` redirect state and ROMs to a test folder.
`dialog` must be installed on the host.

## Known limitations / status

- Verified end-to-end against a mock RomM server and the target AmberELEC image contents.
  The on-device `dialog`/gptokeyb interaction and a real RomM instance have **not** been
  exercised in the author's environment; the first real run is the device test. Check
  `romm-sync.log` and `installed.json` if anything misbehaves.
- Maximum comfort is around collections that fit on the card; there is no on-device
  game-by-game picker beyond the checklist.
- Cover images are whatever RomM serves (`png`/`jpg`/`webp`); webp is saved with a `.webp`
  extension, which some EmulationStation themes won't display.
- Deletion only removes files listed for games this tool installed, and never outside
  `/storage/roms/<system>/`. Games copied to the card by hand are left alone.
- Some systems share folders or naming conventions; mapping is table-driven in
  `PLATFORM_ALIASES` in `romm_sync.py` — extend it if your library uses a slug not listed.
- Multi-disc/folder games are flattened one enclosing directory level when extracted; very
  unusual archive layouts may need manual tidying.

## License

MIT — see [LICENSE](LICENSE).

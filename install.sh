#!/bin/bash
# Install RomM Library Sync onto an AmberELEC SD card that is mounted on this PC.
#
# Usage:
#   ./install.sh <STORAGE_MOUNT> <GAMES_MOUNT>
#
# Example (partitions mounted at /mnt/storage and /mnt/games):
#   ./install.sh /mnt/storage /mnt/games
#
# STORAGE_MOUNT = mount point of the ext4 "STORAGE" partition (contains .config/)
# GAMES_MOUNT   = mount point of the exFAT "GAMES" partition (contains gamedata/)
#
# Run as root (or with sudo) so file ownership/executable bits are correct.
# Safe to re-run: it does not duplicate the Tools menu entry or boot hook.

set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <STORAGE_MOUNT> <GAMES_MOUNT>" >&2
    exit 1
fi

STORAGE="$1"
GAMES="$2"
SRC="$(cd "$(dirname "$0")" && pwd)"

[ -d "$STORAGE/.config/distribution/modules" ] || {
    echo "ERROR: $STORAGE does not look like an AmberELEC STORAGE partition" >&2
    exit 1
}
[ -d "$GAMES/gamedata" ] || {
    echo "ERROR: $GAMES does not look like an AmberELEC GAMES partition" >&2
    exit 1
}

DST="$GAMES/gamedata/romm-sync"
MOD="$STORAGE/.config/distribution/modules"

echo "Installing app to $DST"
mkdir -p "$DST" "$DST/tmp"
install -m 0755 "$SRC/romm_sync.py" "$DST/romm_sync.py"
install -m 0755 "$SRC/update_gamelist.py" "$DST/update_gamelist.py"
install -m 0755 "$SRC/boot-hook.sh" "$DST/boot-hook.sh"
install -m 0644 "$SRC/romm-sync.gptk" "$DST/romm-sync.gptk"
install -m 0755 "$SRC/RomM Sync.sh" "$DST/RomM Sync.sh"
install -m 0644 "$SRC/romm-sync.png" "$DST/romm-sync.png"
install -m 0644 "$SRC/romm-sync-thumb.png" "$DST/romm-sync-thumb.png"

echo "Installing Tools menu launcher into $MOD"
install -m 0755 "$SRC/RomM Sync.sh" "$MOD/RomM Sync.sh"
mkdir -p "$MOD/downloaded_images"
install -m 0644 "$SRC/romm-sync.png" "$MOD/downloaded_images/romm-sync.png"
install -m 0644 "$SRC/romm-sync-thumb.png" "$MOD/downloaded_images/romm-sync-thumb.png"

if command -v python3 >/dev/null 2>&1; then
    python3 "$DST/update_gamelist.py" "$MOD/gamelist.xml"
else
    echo "WARNING: python3 not found on host; Tools menu entry will be added on first boot by boot-hook.sh" >&2
fi

# Keep the tool in the Tools menu across AmberELEC's boot-time rsync of /storage/.config/distribution.
CS="$STORAGE/.config/custom_start.sh"
if [ -f "$CS" ] && ! grep -q "romm-sync/boot-hook.sh" "$CS"; then
    echo "Adding boot hook to $CS"
    HOOK='# Keep the RomM Library Sync tool in the Tools menu across AmberELEC updates
if [ -x /storage/roms/gamedata/romm-sync/boot-hook.sh ]; then
  /storage/roms/gamedata/romm-sync/boot-hook.sh
fi'
    HOOK="$HOOK" python3 - "$CS" <<'PY'
import os, sys
path = sys.argv[1]
hook = os.environ["HOOK"]
s = open(path, "r", encoding="utf-8", errors="replace").read()
marker = "# Any commands that you want to run before the frontend begins should go here"
if marker in s and "romm-sync/boot-hook.sh" not in s:
    s = s.replace(marker, marker + "\n\n" + hook, 1)
    open(path, "w", encoding="utf-8").write(s)
PY
elif [ ! -f "$CS" ]; then
    echo "WARNING: $CS not found; boot persistence hook was not added" >&2
fi

echo "Done. Insert the card into slot 1 of the handheld, boot, then open Tools -> RomM Library Sync."
echo "Login details are remembered after a successful connect; use Clear login details in the app to wipe them."

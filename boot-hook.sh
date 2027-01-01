#!/bin/bash
# Runs from /storage/.config/custom_start.sh at boot, after AmberELEC refreshes
# /storage/.config/distribution from the read-only image. Re-adds this tool to
# the Tools menu without touching any other menu entries.

DATA="/storage/roms/gamedata/romm-sync"
MOD="/storage/.config/distribution/modules"

[ -d "$MOD" ] || exit 0
[ -f "$DATA/RomM Sync.sh" ] || exit 0

cp -f "$DATA/RomM Sync.sh" "$MOD/RomM Sync.sh"
chmod +x "$MOD/RomM Sync.sh"
mkdir -p "$MOD/downloaded_images"
cp -f "$DATA/romm-sync.png" "$MOD/downloaded_images/romm-sync.png" 2>/dev/null
cp -f "$DATA/romm-sync-thumb.png" "$MOD/downloaded_images/romm-sync-thumb.png" 2>/dev/null

/usr/bin/python3 "$DATA/update_gamelist.py" "$MOD/gamelist.xml" 2>/dev/null
exit 0
#!/bin/bash
# RomM Library Sync launcher for AmberELEC Tools menu.
# Real app lives on the GAMES partition so AmberELEC updates do not remove it.

export SDL_GAMECONTROLLERCONFIG_FILE="/storage/.config/SDL-GameControllerDB/gamecontrollerdb.txt"
source /usr/bin/env.sh
export TERM=xterm-color
export DIALOGRC=/etc/amberelec.dialogrc

DATA="/storage/roms/gamedata/romm-sync"

echo -e '\033[?25h\033[?16;224;238c' >/dev/console
clear > /dev/console

cleanup() {
  killall gptokeyb 2>/dev/null
  echo -e '\033[?25l' > /dev/console
  clear > /dev/console
}
trap cleanup EXIT

if [ ! -f "$DATA/romm_sync.py" ]; then
  text_viewer -e -w -t "RomM Library Sync" \
    -m "romm_sync.py is missing from $DATA. Copy the romm-sync folder back to /storage/roms/gamedata/."
  exit 0
fi

gptokeyb "RomM Sync.sh" -c "$DATA/romm-sync.gptk" >/dev/null 2>&1 &
GPTOKEYB_PID=$!

/usr/bin/python3 "$DATA/romm_sync.py"
RC=$?
kill "$GPTOKEYB_PID" 2>/dev/null
exit $RC
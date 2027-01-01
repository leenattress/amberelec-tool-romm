#!/usr/bin/env python3
"""Insert/maintain the RomM Library Sync entry in AmberELEC's Tools gamelist.xml."""
import re
import sys

ENTRY = """\t<game>
\t\t<path>./RomM Sync.sh</path>
\t\t<name>RomM Library Sync</name>
\t\t<desc>Download games from a RomM collection onto this handheld. Username and password are asked at launch and never stored.</desc>
\t\t<developer>RomM</developer>
\t\t<publisher>RomM</publisher>
\t\t<rating>1.0</rating>
\t\t<releasedate>2026</releasedate>
\t\t<genre>Script</genre>
\t\t<thumbnail>./downloaded_images/romm-sync-thumb.png</thumbnail>
\t\t<image>./downloaded_images/romm-sync.png</image>
\t</game>
"""

def main(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            xml = f.read()
    except OSError:
        return 0
    if "./RomM Sync.sh" in xml:
        return 0
    idx = xml.rfind("</gameList>")
    if idx == -1:
        return 0
    xml = xml[:idx] + ENTRY + xml[idx:]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(xml)
    import os
    os.replace(tmp, path)
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "/storage/.config/distribution/modules/gamelist.xml"))
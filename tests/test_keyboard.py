"""PTY test for the on-screen grid keyboard (arrow keys + Enter).

Run: python3 tests/test_keyboard.py
"""

import os
import pty
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = (
    "import sys; sys.path.insert(0, %r); import romm_sync as r; "
    "print('RESULT=' + repr(r.virtual_keyboard('Enter text')))" % REPO
)


def run_keys(keys):
    master, slave = pty.openpty()
    sname = os.ttyname(slave)
    env = dict(os.environ, ROMM_SYNC_CONSOLE=sname, TERM="xterm-256color")
    p = subprocess.Popen(
        [sys.executable, "-c", CODE],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        close_fds=True,
    )
    os.close(slave)
    time.sleep(0.4)
    for k in keys:
        os.write(master, k)
        time.sleep(0.07)
    out, err = p.communicate(timeout=5)
    os.close(master)
    if err:
        sys.stderr.write(err.decode(errors="replace"))
    return out.decode().strip()


def main():
    # Row 0 is the URL row; cursor starts on "http://". Right -> "https://".
    # Down x5 -> action row col1 (SPACE), right x3 -> OK, Enter accepts.
    keys = [b"\x1b[C", b"\r"] + [b"\x1b[B"] * 5 + [b"\x1b[C"] * 3 + [b"\r"]
    assert "RESULT='https://'" in run_keys(keys), run_keys(keys)

    # From "http://" (row 0 col 0): Down x3 -> row "asdfghjkl-" col0; right x5 -> 'h';
    # Enter adds 'h'. Down x2 -> action row col 5 (ESC); left -> OK; Enter accepts.
    keys = [b"\x1b[B"] * 3 + [b"\x1b[C"] * 5 + [b"\r"] + [b"\x1b[B"] * 2 + [b"\x1b[D", b"\r"]
    assert "RESULT='h'" in run_keys(keys), run_keys(keys)

    # Esc cancels.
    assert "RESULT=None" in run_keys([b"\x1b"])

    # Direct typing (USB/desktop keyboard), backspace, then OK via arrows:
    # type 'a', 'b', backspace, 'z' -> "az"; down x5 -> action row col0 (SHIFT),
    # right x4 -> OK, Enter.
    keys = [b"a", b"b", b"\x7f", b"z"] + [b"\x1b[B"] * 5 + [b"\x1b[C"] * 4 + [b"\r"]
    assert "RESULT='az'" in run_keys(keys), run_keys(keys)

    print("KEYBOARD OK")


if __name__ == "__main__":
    main()

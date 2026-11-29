"""Run a Done-when check and print one line when it passes, the tail when it fails.

Usage:
    quiet.py [--lines N] [--timeout S] -- <command ...>

Everything after `--` is the command. One argument after `--` is run as a
shell string (the same way verify.py runs a check); several arguments are run
as an argument list. stdout and stderr are captured together.

Exit 0: prints one line `ok: exit 0 (<seconds>s) <command>` and exits 0.
Non-zero exit: prints `FAILED: exit <code> (<seconds>s) <command>` plus the
last N lines of the captured output (default 40), and exits with the
command's own code. Timeout (default 1800 s): prints
`FAILED: timeout after <S>s <command>` plus the last N lines captured so far,
and exits 124. No command after `--`: usage on stderr, exit 2.
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ladder_state  # noqa: E402

DEFAULT_LINES = 40
DEFAULT_TIMEOUT = 1800


def _tail(text, n):
    lines = text.splitlines()
    return "\n".join(lines[-n:]) if n > 0 else ""


def run(argv):
    if "--" not in argv:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    split = argv.index("--")
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--lines", type=int, default=DEFAULT_LINES)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    args = parser.parse_args(argv[:split])
    command = argv[split + 1:]
    if not command:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    if len(command) == 1:
        shell, cmd = True, command[0]
    else:
        shell, cmd = False, command
    start = time.monotonic()
    bash = ladder_state.find_bash() if shell else None
    if bash:
        # As verify.py runs a check: Git Bash syntax on Windows, and a timeout kills the
        # whole process tree (a grandchild cannot hold the output pipes open).
        try:
            code, out, err = ladder_state.run_tree([bash, "-c", cmd], timeout=args.timeout)
        except OSError as e:
            code, out, err = 127, str(e), ""
        seconds = time.monotonic() - start
        out = out + err
        shown = " ".join(command)
        if code is None:
            print(f"FAILED: timeout after {args.timeout:g}s {shown}")
            tail = _tail(out, args.lines)
            if tail:
                print(tail)
            return 124
        if code == 0:
            print(f"ok: exit 0 ({seconds:.1f}s) {shown}")
            return 0
        print(f"FAILED: exit {code} ({seconds:.1f}s) {shown}")
        tail = _tail(out, args.lines)
        if tail:
            print(tail)
        return code
    try:
        proc = subprocess.run(
            cmd, shell=shell, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", timeout=args.timeout,
        )
    except subprocess.TimeoutExpired as exc:
        seconds = time.monotonic() - start
        out = exc.stdout or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", errors="replace")
        print(f"FAILED: timeout after {args.timeout:g}s {' '.join(command)}")
        tail = _tail(out, args.lines)
        if tail:
            print(tail)
        return 124
    seconds = time.monotonic() - start
    shown = " ".join(command)
    if proc.returncode == 0:
        print(f"ok: exit 0 ({seconds:.1f}s) {shown}")
        return 0
    print(f"FAILED: exit {proc.returncode} ({seconds:.1f}s) {shown}")
    tail = _tail(proc.stdout or "", args.lines)
    if tail:
        print(tail)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))

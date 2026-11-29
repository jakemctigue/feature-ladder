"""Tests for quiet.py: one line for a passing check, the tail for a failing one.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests -p "test_quiet.py"
"""
import contextlib
import io
import sys
import time
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN / "skills" / "orchestration-ladder" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import quiet  # noqa: E402

PY = sys.executable


def run_quiet(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = quiet.run(argv)
    return code, out.getvalue()


class TestQuiet(unittest.TestCase):
    def test_pass_prints_one_line(self):
        code, out = run_quiet(
            ["--", PY, "-c", "print('\\n'.join(str(i) for i in range(200)))"]
        )
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("ok: exit 0"))
        self.assertIn("200", out)  # the command as given contains "range(200)"

    def test_fail_returns_code_and_last_40_lines(self):
        code, out = run_quiet(
            ["--", PY, "-c",
             "print('\\n'.join(f'line {i}' for i in range(100))); raise SystemExit(3)"]
        )
        self.assertEqual(code, 3)
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("FAILED: exit 3"))
        self.assertEqual(len(lines), 41)
        self.assertEqual(lines[1], "line 60")
        self.assertEqual(lines[-1], "line 99")

    def test_lines_option(self):
        code, out = run_quiet(
            ["--lines", "5", "--", PY, "-c",
             "print('\\n'.join(f'line {i}' for i in range(100))); raise SystemExit(1)"]
        )
        self.assertEqual(code, 1)
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("FAILED: exit 1"))
        self.assertEqual(len(lines), 6)
        self.assertEqual(lines[-5:], [f"line {i}" for i in range(95, 100)])

    def test_timeout_returns_124(self):
        code, out = run_quiet(
            ["--timeout", "0.3", "--", PY, "-c",
             "print('started', flush=True); import time; time.sleep(30)"]
        )
        self.assertEqual(code, 124)
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("FAILED: timeout after 0.3s"))

    def test_string_command_timeout_kills_grandchild(self):
        # One string runs like a verify.py check; a child that outlives the timeout
        # must not keep the output pipes open and hang quiet.
        py = PY.replace("\\", "/")
        cmd = (f"\"{py}\" -c \"import subprocess, sys, time; "
               "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); time.sleep(30)\"")
        t0 = time.monotonic()
        code, out = run_quiet(["--timeout", "1", "--", cmd])
        self.assertEqual(code, 124)
        self.assertLess(time.monotonic() - t0, 15)
        self.assertTrue(out.splitlines()[0].startswith("FAILED: timeout after 1s"))

    def test_missing_separator_returns_2(self):
        code, out = run_quiet(["--lines", "5"])
        self.assertEqual(code, 2)

    def test_no_command_after_separator_returns_2(self):
        code, out = run_quiet(["--"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()

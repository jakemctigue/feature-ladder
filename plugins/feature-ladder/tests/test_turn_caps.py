"""Turn caps follow the feature size: the card's max_turns (S 30 / M 30 / L 40), the
--max-turns on the runner command, a worker that hits its cap returning `partial`, and
the external coordinator reading budget.coordinator_turns.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests -p "test_turn_caps.py"
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN / "skills" / "orchestration-ladder" / "scripts"
ROUTER = PLUGIN / "skills" / "complexity-router" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROUTER))

import external_coordinator as ec  # noqa: E402
import external_worker as ew  # noqa: E402
import intake  # noqa: E402

os.environ["FEATURE_LADDER_RECALL"] = "off"
os.environ.pop("FEATURE_LADDER_BUDGET", None)

S_TASK = {"id": "S1", "files": 1, "loc": 10, "modules": 1}
M_TASK = {"id": "M1", "files": 1, "loc": 10, "modules": 1, "persistence": True, "security": True,
          "concurrency": True, "cross_system": True, "irreversible": True}                 # 10 points
L_TASK = dict(M_TASK, id="L1", files=8, loc=400, modules=3, new_dependency=True,
               public_api=True, design_agreed=True)                                          # 20 points

CARD = "TASK T1: x\nRung: implementer\nScope: a.py\nDone when: true\nReturn: Evidence Packet\n"
PACKET = "TASK T1 - done\nChanged: a.py\nChecks run: ok\nRetained: none - n/a"


def capped(text="ran out of turns"):
    return json.dumps({"type": "result", "subtype": "error_max_turns", "is_error": False, "num_turns": 9,
                       "result": text, "usage": {}})


class CardRoute(unittest.TestCase):
    def card(self, task):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, HOME=d, USERPROFILE=d)
            out = subprocess.run([sys.executable, str(ROUTER / "intake.py"), "card", json.dumps(task)],
                                 cwd=d, env=env, capture_output=True, text=True, encoding="utf-8").stdout
        return json.JSONDecoder().raw_decode(out)[0]

    def test_max_turns_follows_the_size(self):
        for task, size, turns in ((S_TASK, "S", 30), (M_TASK, "M", 30), (L_TASK, "L", 40)):
            r = self.card(task)
            self.assertEqual((r["size"], r["max_turns"]), (size, turns), r)

    def test_runner_command_appends_max_turns(self):
        cmd = intake.runner_command(Path("w.py"), Path("c.md"), "T1", "implementer", 5, False, 30)
        self.assertTrue(cmd.endswith("--rung implementer --score 5 --max-turns 30"), cmd)
        self.assertNotIn("--max-turns", intake.runner_command(Path("w.py"), Path("c.md"), "T1", "implementer"))
        self.assertEqual(intake.WORKER_TURNS, {"S": 30, "M": 30, "L": 40})


class WorkerCap(unittest.TestCase):
    def run_worker(self, stdout, code=0):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        (root / ".feature-ladder").mkdir()
        card = root / "T1.md"
        card.write_text(CARD, encoding="utf-8")
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"HOME": str(root), "USERPROFILE": str(root)}), \
                mock.patch.object(ew, "claude_bin", return_value="claude"), \
                mock.patch.object(ew, "get_key", return_value=("k", "test")), \
                mock.patch.object(ew, "usage_usd", return_value=None), \
                mock.patch.object(ew, "_spawn", return_value=(code, stdout, "")), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = ew.run({"--card": str(card), "--id": "T1", "--cwd": str(root), "--max-turns": "20"})
        rec = json.loads((root / ".feature-ladder" / "evidence" / "T1-external.json").read_text(encoding="utf-8"))
        return rc, out.getvalue(), rec

    def test_a_capped_child_with_no_packet_is_a_partial(self):
        rc, out, rec = self.run_worker(capped(), code=1)
        self.assertEqual(rc, 1)
        self.assertTrue(out.startswith("TASK T1 - partial\n"), out)
        self.assertIn("Claims: turn cap of 20 reached before the worker returned a packet", out)
        self.assertIn("Retained: none - turn cap", out)
        self.assertEqual(rec["returned"], 1)
        self.assertIn("turn cap", rec["packet"])

    def test_a_capped_childs_last_lines_go_into_the_risks_line(self):
        text = "\n".join(f"step {i}" for i in range(30))
        rc, out, _ = self.run_worker(capped(text), code=1)
        self.assertEqual(rc, 1)
        risks = next(ln for ln in out.splitlines() if ln.startswith("Risks:"))
        self.assertIn("step 29", risks)
        self.assertIn("step 15", risks)
        self.assertNotIn("step 14", risks)

    def test_a_capped_child_that_returned_a_packet_keeps_it(self):
        rc, out, _ = self.run_worker(capped(PACKET))
        self.assertEqual(rc, 0)
        self.assertIn("TASK T1 - done", out)
        self.assertNotIn("turn cap", out)


class CoordinatorTurns(unittest.TestCase):
    def turns(self, run_json, args=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        (root / ".feature-ladder").mkdir()
        if run_json is not None:
            (root / ".feature-ladder" / "run.json").write_text(json.dumps(run_json), encoding="utf-8")
        prompt = root / "p.md"
        prompt.write_text("Feature request", encoding="utf-8")
        seen = {}

        def fake(cmd, cwd, env, stdin, timeout):
            seen["cmd"] = list(cmd)
            return 0, json.dumps({"type": "result", "result": "done", "num_turns": 1, "usage": {}}), ""

        with mock.patch.dict(os.environ, {"HOME": str(root), "USERPROFILE": str(root)}), \
                mock.patch.object(ew, "claude_bin", return_value="claude"), \
                mock.patch.object(ew, "get_key", return_value=("k", "test")), \
                mock.patch.object(ew, "usage_usd", return_value=None), \
                mock.patch.object(ew, "_spawn", side_effect=fake), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ec.run({"--cwd": str(root), "--prompt-file": str(prompt), **(args or {})})
        return seen["cmd"][seen["cmd"].index("--max-turns") + 1]

    def test_run_json_budget_sets_the_turns(self):
        self.assertEqual(self.turns({"active": True, "budget": {"coordinator_turns": 12}}), "12")

    def test_an_explicit_flag_wins(self):
        self.assertEqual(self.turns({"budget": {"coordinator_turns": 12}}, {"--max-turns": "7"}), "7")

    def test_no_usable_budget_keeps_the_configured_turns(self):
        for run_json in (None, {"budget": {"coordinator_turns": 0}}, {"budget": {"coordinator_turns": "12"}}, {"budget": "unset"}):
            self.assertEqual(self.turns(run_json), str(ec.ORCH_DEFAULTS["max_turns"]), run_json)


if __name__ == "__main__":
    unittest.main()

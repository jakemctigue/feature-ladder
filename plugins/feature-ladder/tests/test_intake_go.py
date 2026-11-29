"""Tests for `intake.py go`: one call from request to card when nothing
needs asking. recall.py and confidence.py are faked by patching
intake._run (git still runs for real); the skill selector runs for real.

Run from the repo root:
  python -m unittest discover -s plugins/feature-ladder/tests -p "test_intake_go.py"
"""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN = Path(__file__).resolve().parents[1]
ROUTER = PLUGIN / "skills" / "complexity-router" / "scripts"
sys.path.insert(0, str(ROUTER))
sys.path.insert(0, str(PLUGIN / "skills" / "orchestration-ladder" / "scripts"))

import intake  # noqa: E402
import session_budget  # noqa: E402

REQUEST = "add retry to the upload client"
REAL_RUN = intake._run


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          cwd=str(cwd), check=True, capture_output=True, text=True, encoding="utf-8").stdout


def make_repo(tmp):
    root = Path(tmp).resolve() / "repo"
    root.mkdir()
    git(root, "init", "-q")
    for rel, text in {"src/upload_client.py": "def upload():\n    return 1\n",
                      "tests/test_upload_client.py": "def test_ok():\n    assert True\n"}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return root


def high_values():
    """Every router field at its small-feature value; given to go via --fields
    each becomes high confidence, so decide has nothing to ask."""
    return {"kind": "code", "files": 2, "loc": 40, "modules": 1, "public_api": False, "persistence": False,
            "security": False, "concurrency": False, "cross_system": False, "new_dependency": False,
            "no_tests": False, "irreversible": False, "ambiguity": 1, "novelty": 0, "blast_radius": 1,
            "design_agreed": False}


def fake_run(recall=(0, json.dumps({"memory": "Memory: [test-strategy] fixture fact"})),
             confidence=(0, json.dumps({"decision": "proceed"}))):
    """Stand-in for intake._run: recall.py and confidence.py are faked, other
    commands (git, from scan) run for real."""
    def _run(cmd, cwd):
        cmd = [str(c) for c in cmd]
        if any("recall.py" in c for c in cmd[:3]):
            return recall
        if any("confidence.py" in c for c in cmd[:3]):
            return confidence
        return REAL_RUN(cmd, cwd)
    return _run


class GoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.root = make_repo(self.tmp)
        # the once-per-session questions are answered, so decide lists nothing
        session_budget.set_orchestrator(str(self.root), "glm")
        session_budget.set_size(str(self.root), "S")

    def go(self, *args, run=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(intake, "_run", run or fake_run()), \
                mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err):
            code = intake.main(["go", "--cwd", str(self.root), *args])
        return code, out.getvalue(), err.getvalue()

    def fields_json(self, skip=()):
        return json.dumps({k: v for k, v in high_values().items() if k not in skip})

    def test_fast_path(self):
        code, out, _ = self.go(REQUEST, "--fields", self.fields_json(), "--paths", "src/upload_client.py")
        self.assertEqual(code, 0, out)
        obj = json.loads(out)  # one JSON object and nothing else
        self.assertTrue(obj["fast"])
        self.assertTrue(Path(obj["intake"]).exists())
        self.assertTrue(obj["skills_block"].startswith("## Skills for this task"))
        self.assertEqual(obj["memory"], "Memory: [test-strategy] fixture fact")
        self.assertEqual(obj["confidence"], {"decision": "proceed"})
        route, pc = obj["route"], obj["plan_card"]
        self.assertEqual(pc["id"], "T1")
        self.assertEqual(pc["max_turns"], route["max_turns"])
        self.assertEqual(pc["size"], route["size"])
        self.assertEqual(pc["agent"], route["agent"])
        self.assertEqual(pc["score"], route["score"])
        self.assertEqual(pc["runner"], "external" if route["runner"]["kind"] == "external" else "plan")
        self.assertEqual(pc["card_file"], route["runner"].get("card_file")
                         or str(Path(self.root) / ".feature-ladder" / "cards" / "T1.md"))
        self.assertFalse(pc["no_bs"])
        self.assertEqual(pc["checks"], [])
        self.assertEqual(pc["scope"], ["src/upload_client.py"])

    def test_paths_stop_at_the_next_flag(self):
        code, out, _ = self.go(REQUEST, "--paths", "src/upload_client.py", "tests/test_upload_client.py",
                               "--fields", self.fields_json())
        self.assertEqual(code, 0, out)
        obj = json.loads(out)
        self.assertTrue(obj["fast"])
        self.assertEqual(obj["plan_card"]["scope"], ["src/upload_client.py", "tests/test_upload_client.py"])

    def test_the_selector_runs_in_the_repo_that_go_resolved(self):
        calls, real = [], subprocess.run

        def spy(cmd, *a, **kw):
            if any("select_skills.py" in str(c) for c in cmd[:3]):
                calls.append(kw.get("cwd"))
            return real(cmd, *a, **kw)

        with mock.patch.object(intake.subprocess, "run", side_effect=spy):
            code, out, _ = self.go(REQUEST, "--fields", self.fields_json())
        self.assertEqual(code, 0, out)
        self.assertEqual([str(self.root)], calls)

    def test_low_confidence_field_asks(self):
        # ambiguity keeps the scan's low confidence, and ambiguity >= 2 changes
        # the route (design step + rung), so go cannot go fast
        code, out, _ = self.go(REQUEST, "--fields", self.fields_json(skip=("ambiguity",)))
        self.assertEqual(code, 0, out)
        obj = json.loads(out)
        self.assertFalse(obj["fast"])
        self.assertTrue(Path(obj["proposal"]).exists())
        self.assertIn("ambiguity", [q["field"] for q in obj["decide"]["questions"]])

    def test_recall_failure_is_not_fatal(self):
        code, out, _ = self.go(REQUEST, "--fields", self.fields_json(), run=fake_run(recall=(1, "")))
        self.assertEqual(code, 0, out)
        obj = json.loads(out)
        self.assertTrue(obj["fast"])
        self.assertEqual(obj["memory"], "Memory: none (recall unavailable)")

    def test_unknown_field_exits_2(self):
        code, out, err = self.go(REQUEST, "--fields", json.dumps({"bogus": 1}))
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("bogus", err)


if __name__ == "__main__":
    unittest.main()

"""Tests for the selector's MCP servers: rules pick servers like skills, only
configured servers are chosen, the config goes to --mcp-out and no config value
is ever printed.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests -p "test_select_mcp.py"
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN / "skills" / "skill-selector" / "scripts" / "select_skills.py"
sys.path.insert(0, str(SCRIPT.parent))

import select_skills  # noqa: E402
SECRET = "sk-secret-value-123"


def make_repo(tmp, mcp_rules=None, max_mcp=None, project_mcp=None, user_mcp=None):
    root = Path(tmp).resolve() / "repo"
    (root / ".git").mkdir(parents=True)
    home = Path(tmp).resolve() / "home"
    home.mkdir()
    fl = root / ".feature-ladder"
    fl.mkdir()
    rules = {"disable": ["tdd", "tdd-app"]}
    if mcp_rules is not None:
        rules["mcp_rules"] = mcp_rules
    if max_mcp is not None:
        rules["max_mcp"] = max_mcp
    (fl / "skill-rules.json").write_text(json.dumps(rules), encoding="utf-8")
    if project_mcp is not None:
        (root / ".mcp.json").write_text(json.dumps({"mcpServers": project_mcp}), encoding="utf-8")
    if user_mcp is not None:
        (home / ".claude.json").write_text(json.dumps({"mcpServers": user_mcp}), encoding="utf-8")
    return root


def run(root, *args):
    home = str(root.parent / "home")
    env = dict(os.environ, HOME=home, USERPROFILE=home)
    r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(root), env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    return r.returncode, r.stdout, r.stderr


def task(text, paths=("x.py",), role="implementer"):
    return json.dumps({"role": role, "kind": "code", "paths": list(paths), "text": text})


CTX7 = {"command": "npx", "args": ["ctx7"], "env": {"API_KEY": SECRET}}


class SelectMcp(unittest.TestCase):
    def test_matching_configured_server_is_chosen_and_config_not_printed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, project_mcp={"context7": CTX7})
            out = root / ".feature-ladder" / "cards" / "T1-mcp.json"
            code, stdout, stderr = run(root, "--mcp-out", str(out), task("upgrade the framework"))
            self.assertEqual(code, 0, stderr)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), {"servers": ["context7"]})
            self.assertNotIn(SECRET, out.read_text(encoding="utf-8"))  # names only: never a config
            self.assertIn("## MCP servers for this task", stdout)
            self.assertIn("context7 (names:", stdout)
            self.assertNotIn(SECRET, stdout + stderr)
            self.assertNotIn("Not configured", stdout)
            self.assertIn("cards/", (root / ".feature-ladder" / ".gitignore").read_text(encoding="utf-8"))

    def test_no_matching_rule_writes_empty_servers_and_says_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, project_mcp={"context7": CTX7})
            out = root / "mcp.json"
            code, stdout, _ = run(root, "--mcp-out", str(out), task("rename a local variable"))
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), {"servers": []})
            self.assertIn("None. Work without MCP tools.", stdout)

    def test_unconfigured_server_is_reported_not_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            out = root / "mcp.json"
            code, stdout, _ = run(root, "--mcp-out", str(out), task("fix the page", paths=["a.tsx"]))
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), {"servers": []})
            self.assertIn("None. Work without MCP tools.", stdout)
            self.assertIn("Not configured on this machine: playwright", stdout)
            code, stdout, _ = run(root, task("fix the page", paths=["a.tsx"]))
            data = json.loads(stdout)
            self.assertEqual(data["mcp"]["servers"], [])
            self.assertEqual(data["mcp"]["unconfigured"], [{"server": "playwright", "rule": "playwright"}])

    def test_max_mcp_is_respected_highest_priority_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = [{"id": f"r{i}", "server": f"s{i}", "priority": i, "when": {"keywords": ["go"]}}
                     for i in (1, 2, 3)]
            root = make_repo(tmp, mcp_rules=rules, max_mcp=2,
                             project_mcp={"s1": {"command": "a"}, "s2": {"command": "b"}, "s3": {"command": "c"}})
            code, stdout, _ = run(root, task("go"))
            self.assertEqual(code, 0)
            data = json.loads(stdout)["mcp"]
            self.assertEqual([s["server"] for s in data["servers"]], ["s3", "s2"])
            self.assertEqual(data["unconfigured"], [])

    def test_project_mcp_json_wins_over_user_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, project_mcp={"context7": {"command": "project"}},
                             user_mcp={"context7": {"command": "user"}, "playwright": {"command": "pw"}})
            out = root / "mcp.json"
            code, _, stderr = run(root, "--mcp-out", str(out), task("add an sdk", paths=["a.html"]))
            self.assertEqual(code, 0, stderr)
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")), {"servers": ["context7", "playwright"]})
            # the project's .mcp.json wins when a name is resolved
            home = str(root.parent / "home")
            with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}):
                configured = select_skills.configured_mcp(root)
            self.assertEqual(configured["context7"], {"command": "project"})
            self.assertEqual(configured["playwright"], {"command": "pw"})

    def test_malformed_mcp_rules_and_max_mcp_do_not_stop_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp, mcp_rules=["x", 3, {"id": "ok", "server": "s1", "when": {"keywords": ["go"]}}],
                             max_mcp="two", project_mcp={"s1": {"command": "a"}})
            code, stdout, stderr = run(root, task("go"))
            self.assertEqual(code, 0, stderr)
            self.assertIn("skills", json.loads(stdout))
            (root / ".feature-ladder" / "skill-rules.json").write_text(
                json.dumps({"mcp_rules": ["x"], "max_mcp": "two", "disable": "nope"}), encoding="utf-8")
            code, stdout, stderr = run(root, task("go"))
            self.assertEqual(code, 0, stderr)
            self.assertEqual(json.loads(stdout)["mcp"]["servers"], [])

    def test_legacy_prefix_skill_names_still_resolve(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            home = str(root.parent / "home")
            with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}):
                names = {n for n, _, _ in select_skills.inventory_entries()}
            self.assertIn("model-router:worker-contract", names)
            self.assertIn("feature-ladder:worker-contract", names)

    def test_malformed_config_files_count_as_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(tmp)
            (root / ".mcp.json").write_text("{nope", encoding="utf-8")
            (root.parent / "home" / ".claude.json").write_text("[]", encoding="utf-8")
            out = root / "mcp.json"
            code, stdout, _ = run(root, "--mcp-out", str(out), task("upgrade the library"))
            self.assertEqual(code, 0)
            self.assertIn("Not configured on this machine: context7", stdout)


if __name__ == "__main__":
    unittest.main()

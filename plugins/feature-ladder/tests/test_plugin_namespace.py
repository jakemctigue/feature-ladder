"""The plugin's namespace is `model-router`; the folder, state dir, tags and branches keep `feature-ladder`.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[1]
LADDER = PLUGIN / "skills" / "orchestration-ladder" / "scripts"
SELECTOR = PLUGIN / "skills" / "skill-selector" / "scripts"
sys.path.insert(0, str(LADDER))
sys.path.insert(0, str(SELECTOR))

import select_skills  # noqa: E402
import session_budget  # noqa: E402

OLD = ("/feature-ladder:", "mcp__plugin_feature-ladder_")


def prompt_files():
    for folder in ("commands", "agents", "references"):
        yield from sorted((PLUGIN / folder).rglob("*.md"))
    yield from sorted((PLUGIN / "skills").glob("*/SKILL.md"))


class NoOldNamespace(unittest.TestCase):
    def test_prompts_name_the_plugin_model_router(self):
        bad = []
        for f in prompt_files():
            text = f.read_text(encoding="utf-8")
            bad += [f"{f.relative_to(PLUGIN)}: {o}" for o in OLD if o in text]
        self.assertEqual(bad, [])


class Manifests(unittest.TestCase):
    def test_plugin_json_name(self):
        data = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "model-router")

    def test_marketplace_renames_the_old_name(self):
        data = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        renames = data.get("renames") or {}
        for entry in data.get("plugins", []):
            renames = renames or entry.get("renames") or {}
        self.assertEqual(renames.get("feature-ladder"), "model-router")


class Emitted(unittest.TestCase):
    def test_selector_prefix(self):
        self.assertEqual(select_skills.PLUGIN_NAME, "model-router")


class BudgetHookCountsBothPrefixes(unittest.TestCase):
    def spawn(self, agent_type):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / ".feature-ladder").mkdir()
            session_budget.set_size(root, "S")
            payload = {"tool_name": "Agent", "cwd": str(root),
                       "tool_input": {"subagent_type": agent_type, "model": "haiku", "prompt": "x"}}
            r = subprocess.run([sys.executable, str(LADDER / "session_budget.py"), "--pretooluse"],
                               input=json.dumps(payload), capture_output=True, text=True, timeout=60)
            return r.stdout.strip(), session_budget.status(root)["used"]

    def test_current_prefix_is_counted(self):
        self.assertEqual(self.spawn("model-router:codex-reviewer"), ("", 1))

    def test_legacy_prefix_is_counted(self):
        self.assertEqual(self.spawn("feature-ladder:codex-reviewer"), ("", 1))

    def test_other_agents_are_not(self):
        self.assertEqual(self.spawn("Explore"), ("", 0))


if __name__ == "__main__":
    unittest.main()

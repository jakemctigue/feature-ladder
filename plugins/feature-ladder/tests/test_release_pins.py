"""The README and the Claude app skill must point at the release in plugin.json, and what the app
skill fetches at that release must exist in the repo at the paths it names."""
import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PLUGIN = REPO / "plugins" / "feature-ladder"
SKILL = REPO / "claude-app" / "model-ladder-router" / "SKILL.md"
VERSION = "v" + json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]


def skill_text():
    return SKILL.read_text(encoding="utf-8")


class ReleasePins(unittest.TestCase):
    def test_readme_names_the_plugin_version(self):
        m = re.search(r"currently `(v\d+\.\d+\.\d+)`", (REPO / "README.md").read_text(encoding="utf-8"))
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), VERSION)

    def test_app_skill_pins_exactly_the_plugin_version(self):
        pins = set(re.findall(r"\bv\d+\.\d+\.\d+\b", skill_text()))
        self.assertEqual(pins, {VERSION})

    def test_every_plugin_path_the_app_skill_names_exists(self):
        """Paths under the fetched root (`<root>/skills/...`, `.feature-ladder/vX/skills/...`) are plugin paths."""
        pattern = r"(?:<root>|\.feature-ladder/v\d+\.\d+\.\d+)/((?:skills|commands|agents|references|hooks)/[\w./-]+)"
        paths = set(re.findall(pattern, skill_text()))
        self.assertTrue(paths)
        for rel in sorted(paths):
            with self.subTest(path=rel):
                self.assertTrue((PLUGIN / rel).exists(), rel)

    def test_files_read_by_path_come_with_the_fetched_plugin(self):
        # external_worker.py reads worker-contract/SKILL.md for GLM cards; select_skills.py reads the rules.
        self.assertTrue((PLUGIN / "skills" / "worker-contract" / "SKILL.md").is_file())
        self.assertTrue((PLUGIN / "skills" / "skill-selector" / "skill-rules.json").is_file())

    def test_every_script_the_app_skill_tells_the_app_to_run_exists(self):
        scripts = {p.name for p in PLUGIN.glob("skills/*/scripts/*.py")}
        names = set(re.findall(r"\b([a-z_]+\.py)\b", skill_text()))
        self.assertTrue(names)
        for name in sorted(names):
            with self.subTest(script=name):
                self.assertIn(name, scripts)


if __name__ == "__main__":
    unittest.main()

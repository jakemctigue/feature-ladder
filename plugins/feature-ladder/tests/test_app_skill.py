"""The Claude app skill is a small bootstrap that fetches this plugin at its release tag and follows
the plugin's own files. These tests pin that the bootstrap stays small, names the right release and
only points at files that exist in the plugin."""
import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[1]
APP_DIR = REPO / "claude-app" / "model-ladder-router"
SKILL = APP_DIR / "SKILL.md"
DIFFS = APP_DIR / "references" / "app-differences.md"
VERSION = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
LIMIT = 6000


def text(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def commands_listed():
    """Sub-commands in the skill's table (first column, backticked first word), without the default."""
    section = text(SKILL).split("## Sub-commands", 1)[1].split("\n## ", 1)[0]
    names = []
    for line in section.splitlines():
        if line.startswith("|") and not line.startswith("|---") and not line.startswith("| Say"):
            first = line.split("|")[1]
            names.append(re.search(r"`([a-z:-]+)", first).group(1))
    return names


class Size(unittest.TestCase):
    def test_skill_and_differences_stay_small(self):
        # Counted with LF endings: a Windows checkout may hold the same file with CRLF.
        self.assertLessEqual(len(SKILL.read_bytes().replace(b"\r\n", b"\n")), LIMIT)
        self.assertLessEqual(len(DIFFS.read_bytes().replace(b"\r\n", b"\n")), LIMIT)

    def test_frontmatter_name(self):
        self.assertRegex(text(SKILL), r"\A---\nname: model-ladder-router\n")


class Fetch(unittest.TestCase):
    def test_every_version_pin_is_the_plugin_version(self):
        body = text(SKILL)
        pins = set(re.findall(r"\bv\d+\.\d+\.\d+\b", body)) | set(re.findall(r"-(\d+\.\d+\.\d+)\b", body))
        self.assertEqual({p.lstrip("v") for p in pins}, {VERSION})
        for pattern in (r"archive/refs/tags/v(\d+\.\d+\.\d+)\.tar\.gz",
                        r"\.feature-ladder/v(\d+\.\d+\.\d+)/",
                        r"--branch v(\d+\.\d+\.\d+) ",
                        r"feature-ladder-(\d+\.\d+\.\d+)/plugins"):
            with self.subTest(pattern=pattern):
                found = set(re.findall(pattern, body))
                self.assertEqual(found, {VERSION})

    def test_tar_command_matches_the_repo_layout(self):
        m = re.search(r"tar -xz --strip-components=(\d+) -C \S+ (\S+)", text(SKILL))
        self.assertIsNotNone(m)
        strip, member = int(m.group(1)), m.group(2)
        self.assertTrue(member.endswith("plugins/feature-ladder"))
        self.assertEqual(strip, 3)
        # <archive root>/plugins/feature-ladder has three leading path parts.
        self.assertEqual(len(member.split("/")), strip)
        self.assertTrue((REPO / member.split("/", 1)[1]).is_dir())

    def test_fetch_check_script_and_clone_root_exist(self):
        body = text(SKILL)
        self.assertIn("FETCH_OK", body)
        self.assertIn(".feature-ladder/repo/plugins/feature-ladder", body)
        self.assertTrue((PLUGIN / "skills" / "complexity-router" / "scripts" / "route.py").is_file())
        for folder in ("commands", "agents", "references", "skills", "hooks"):
            self.assertTrue((PLUGIN / folder).is_dir(), folder)

    def test_hard_rules_are_in_the_core(self):
        body = text(SKILL)
        for phrase in ("by judgment", "Fable", "secret value", "hard stop"):
            self.assertIn(phrase, body)


class Pointers(unittest.TestCase):
    def test_every_listed_sub_command_has_a_plugin_command_file(self):
        names = commands_listed()
        self.assertIn("feature", names)
        for name in ("feature:nobs", "brainstorm", "research", "route", "scope", "skills",
                     "workers", "recall", "wrap", "codex-review"):
            self.assertIn(name, names)
        for name in names:
            if name == "feature":
                continue
            with self.subTest(command=name):
                self.assertTrue((PLUGIN / "commands" / (name.replace(":", "/") + ".md")).is_file())

    def test_every_script_named_exists_in_the_plugin(self):
        scripts = {p.name for p in PLUGIN.glob("skills/*/scripts/*.py")}
        for path in (SKILL, DIFFS):
            for name in sorted(set(re.findall(r"\b([a-z_]+\.py)\b", text(path)))):
                with self.subTest(file=path.name, script=name):
                    self.assertIn(name, scripts)

    def test_every_agent_named_exists_in_the_plugin(self):
        for path in (SKILL, DIFFS):
            for name in sorted(set(re.findall(r"\bagents/([a-z-]+)\.md\b", text(path)))):
                with self.subTest(file=path.name, agent=name):
                    self.assertTrue((PLUGIN / "agents" / f"{name}.md").is_file())

    def test_skill_points_at_its_differences_file(self):
        self.assertIn("references/app-differences.md", text(SKILL))


if __name__ == "__main__":
    unittest.main()

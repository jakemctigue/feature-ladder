"""The prompt cores stay small and every reference is reachable.

commands/feature.md, agents/coordinator.md and skills/orchestration-ladder/SKILL.md
are loaded whole and re-read every turn, so each is a core of at most 8,192 bytes;
what only one switch or situation needs lives in references/ and is read on demand.
"""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[1]
REFS = PLUGIN / "references"
LIMIT = 8192
CORES = [PLUGIN / "commands" / "feature.md", PLUGIN / "agents" / "coordinator.md",
         PLUGIN / "skills" / "orchestration-ladder" / "SKILL.md"]
APP = REPO / "claude-app" / "model-ladder-router" / "SKILL.md"


def text(path):
    return path.read_text(encoding="utf-8")


def frontmatter(path):
    parts = text(path).split("---")
    return parts[1] if text(path).startswith("---") and len(parts) > 2 else ""


def prompt_files():
    """Every file that may name a reference: the cores and all command files."""
    return CORES + sorted((PLUGIN / "commands").rglob("*.md"))


class Sizes(unittest.TestCase):
    def test_each_core_is_at_most_8192_bytes(self):
        for path in CORES:
            with self.subTest(core=path.name):
                self.assertLessEqual(len(path.read_bytes()), LIMIT)

    def test_the_retired_claude_app_skill_is_a_short_notice(self):
        self.assertLessEqual(len(APP.read_bytes()), 1500)
        body = text(APP)
        for command in ("/feature-ladder:feature", "/feature-ladder:feature:nobs",
                        "/feature-ladder:brainstorm", "/feature-ladder:research"):
            with self.subTest(command=command):
                self.assertIn(command, body)


class Commands(unittest.TestCase):
    def test_the_command_files_exist_with_a_description(self):
        for rel in ("commands/feature/nobs.md", "commands/brainstorm.md", "commands/research.md"):
            with self.subTest(command=rel):
                path = PLUGIN / rel
                self.assertTrue(path.is_file(), rel)
                self.assertRegex(frontmatter(path), r"(?m)^description:\s*\S")

    def test_nobs_and_brainstorm_read_their_reference_and_the_feature_command(self):
        nobs = text(PLUGIN / "commands" / "feature" / "nobs.md")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/references/no-bs.md", nobs)
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/commands/feature.md", nobs)
        brainstorm = text(PLUGIN / "commands" / "brainstorm.md")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/references/brainstorm.md", brainstorm)
        self.assertIn("--from-brainstorm", brainstorm)

    def test_the_three_alias_switches_still_work_on_feature(self):
        feature = text(PLUGIN / "commands" / "feature.md")
        for switch in ("--brainstorm", "--from-brainstorm", "--no-bs"):
            with self.subTest(switch=switch):
                self.assertIn(switch, feature)


class References(unittest.TestCase):
    def test_every_reference_is_named_by_a_core_or_a_command(self):
        named = "\n".join(text(p) for p in prompt_files())
        refs = sorted(REFS.glob("*.md"))
        self.assertTrue(refs)
        for ref in refs:
            with self.subTest(reference=ref.name):
                self.assertRegex(named, r"(?<![\w-])" + re.escape(ref.name) + r"(?![\w.-])")

    def test_every_reference_a_core_or_command_names_exists(self):
        for path in prompt_files():
            body = text(path)
            names = set(re.findall(r"references/([A-Za-z0-9_-]+\.md)", body))
            names |= set(re.findall(r"`([a-z0-9-]+\.md)`", body))
            for name in sorted(names):
                with self.subTest(file=path.name, reference=name):
                    self.assertTrue((REFS / name).is_file(), name)

    def test_a_reference_is_never_a_command(self):
        # Every file under commands/ becomes a slash command; references must stay out of it.
        self.assertFalse(list((PLUGIN / "commands").rglob("references")))


if __name__ == "__main__":
    unittest.main()

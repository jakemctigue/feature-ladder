"""Every plugin agent lists the built-in tools it may use and no MCP tools, except
the one Hindsight recall that scoper and coordinator make on recall.py's mcp_fallback.

An agent file cannot vary its tools per card, so each role gets a fixed
`tools:` allowlist. A `disallowedTools` denylist would let the agent inherit
every MCP tool the user has connected and load all their schemas.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests
"""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
AGENTS = sorted(PLUGIN.glob("agents/*.md"))
READ_ONLY = ("scoper", "evidence-collector", "codex-reviewer", "second-opinion")
RECALL = "mcp__plugin_model-router_hindsight__recall"
KEY = re.compile(r"^([A-Za-z0-9_-]+):[ \t]*(.*)$")


def frontmatter_lists(path):
    """Return {key: [items]} for the block-list keys in the frontmatter, and the key set."""
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert m, f"{path.name}: no frontmatter"
    keys, lists, current = set(), {}, None
    for line in m.group(1).split("\n"):
        k = KEY.match(line)
        if k:
            current = k.group(1)
            keys.add(current)
            lists[current] = []
        elif current and line.strip().startswith("- "):
            lists[current].append(line.strip()[2:].strip())
    return keys, lists


class AgentToolsTests(unittest.TestCase):
    def test_there_are_agents(self):
        self.assertTrue(AGENTS)

    def test_every_agent_has_a_tools_allowlist_and_no_denylist(self):
        for path in AGENTS:
            keys, lists = frontmatter_lists(path)
            with self.subTest(agent=path.name):
                self.assertIn("tools", keys)
                self.assertTrue(lists["tools"], "tools list is empty")
                self.assertNotIn("disallowedTools", keys)

    def test_the_only_mcp_tool_is_hindsight_recall_for_scoper_and_coordinator(self):
        # recall.py prints `mcp_fallback` and those two agents then make one Hindsight recall.
        for path in AGENTS:
            _, lists = frontmatter_lists(path)
            tools = lists.get("tools", [])
            allowed = [RECALL] if path.stem in ("scoper", "coordinator") else []
            with self.subTest(agent=path.name):
                self.assertEqual(allowed, [t for t in tools if t.startswith("mcp__")])

    def test_no_skill_except_integrator(self):
        for path in AGENTS:
            _, lists = frontmatter_lists(path)
            tools = lists.get("tools", [])
            with self.subTest(agent=path.name):
                if path.stem != "integrator":
                    self.assertNotIn("Skill", tools)

    def test_read_only_roles_cannot_edit(self):
        for name in READ_ONLY:
            _, lists = frontmatter_lists(PLUGIN / "agents" / f"{name}.md")
            with self.subTest(agent=name):
                self.assertNotIn("Edit", lists.get("tools", []))


if __name__ == "__main__":
    unittest.main()

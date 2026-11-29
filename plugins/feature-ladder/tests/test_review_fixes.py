"""Regression tests for the code review of the token-efficiency branch that have no
closer home: the hooks file's retain matcher.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests -p "test_review_fixes.py"
"""
import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]


class HooksMatchers(unittest.TestCase):
    def test_post_retain_matcher_covers_the_legacy_server_too(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        matchers = [g["matcher"] for g in hooks["hooks"]["PostToolUse"]]
        self.assertEqual(1, len(matchers))
        rx = re.compile(matchers[0])
        for server in ("model-router", "feature-ladder"):
            self.assertTrue(rx.fullmatch(f"mcp__plugin_{server}_hindsight__retain"), server)
        self.assertFalse(rx.fullmatch("mcp__plugin_model-router_hindsight__recall"))


if __name__ == "__main__":
    unittest.main()

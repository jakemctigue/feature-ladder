"""Tests for the per-role skill-text cap: the first chosen skill is cut to fit
the role's budget instead of dropped, later skills must still fit whole in what
remains, a budget of 0 still gives nothing, and the shipped budgets say so.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN / "skills" / "skill-selector" / "scripts"))

import select_skills as ss  # noqa: E402

SHIPPED = json.loads((PLUGIN / "skills" / "skill-selector" / "skill-rules.json").read_text(encoding="utf-8"))
SETTINGS = {"max_skills": 3, "max_chars": 20000, "max_chars_by_role": {"implementer": 6000, "mechanic": 0}}
NOTE = ("(Cut to fit this role's budget. The rest is in {path}; "
        "read it only if you need it.)")


def section(i):
    """One markdown section: 714 chars (715 for a two-digit number)."""
    return f"## Section {i}\n" + chr(96 + i % 26) * 700 + "\n"


# 13 sections = 9,286 chars. Section starts: 0, 714, ..., the last heading
# inside a 6,000 budget is section 9 at offset 8*714 = 5,712 (section 10 at
# 6,426 does not fit).
BODY = "".join(section(i) for i in range(1, 14))

RULES = [
    {"id": "big", "skill": "big", "priority": 90, "when": {"keywords": ["thing"]}},
    {"id": "small", "skill": "small", "priority": 40, "when": {"roles": ["implementer"], "kinds": ["code"]}},
    {"id": "medium", "skill": "medium", "priority": 30, "when": {"roles": ["implementer"], "kinds": ["code"]}},
]
TASK = {"role": "implementer", "kind": "code", "paths": [], "text": "do the thing", "flags": {}}


class CutToBudget(unittest.TestCase):
    """An implementer card whose top skill is larger than the budget."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.paths = {name: self._skill(name, body) for name, body in
                      (("big", BODY), ("small", "s" * 200), ("medium", "m" * 400))}

    def _skill(self, name, body):
        p = self.dir / name / "SKILL.md"
        p.parent.mkdir(parents=True)
        p.write_text(f"---\nname: {name}\ndescription: about {name}\n---\n{body}", encoding="utf-8")
        return p

    def select(self, task=TASK):
        return ss.select(task, SETTINGS, RULES, self.paths)

    def test_the_first_chosen_skill_is_cut_to_the_budget_not_dropped(self):
        r = self.select()
        self.assertEqual([s["skill"] for s in r["skills"]], ["big", "small"])
        big = r["skills"][0]
        self.assertTrue(big["truncated"])
        self.assertEqual(big["chars"], 8 * 714)   # sections 1-8: the last heading inside the budget
        self.assertLessEqual(big["chars"], SETTINGS["max_chars_by_role"]["implementer"])

    def test_a_later_skill_fits_whole_in_the_remainder_or_is_dropped(self):
        r = self.select()
        # 5,712 cut chars leave 288: "small" (200) is included whole, "medium" (400) is not
        self.assertEqual(r["total_chars"], 8 * 714 + 200)
        self.assertEqual(r["dropped"], [{"skill": "medium",
                                         "reason": "over max_chars for this role (400 chars, budget 6000)"}])

    def test_the_file_carries_the_cut_text_and_the_note(self):
        r = self.select()
        out = self.dir / "out.md"
        line = ss.write_out(r, out)
        text = out.read_text(encoding="utf-8")
        note = NOTE.format(path=self.paths["big"])
        self.assertIn(note, text)
        # cut at a heading boundary: section 8 is there, section 9's heading is not
        self.assertIn("## Section 8", text)
        self.assertNotIn("## Section 9", text)
        body_part = text.split("### Skill: big\n", 1)[1].split(note, 1)[0]
        self.assertLessEqual(len(body_part), SETTINGS["max_chars_by_role"]["implementer"])
        # the printed size is what was actually written, not the full 9,286
        self.assertIn(f"{r['total_chars']:,} chars", line)
        self.assertEqual(r["total_chars"], 8 * 714 + 200)

    def test_a_budget_of_zero_still_gives_nothing(self):
        r = self.select({"role": "mechanic", "kind": "code", "paths": [], "text": "do the thing", "flags": {}})
        self.assertEqual((r["skills"], r["total_chars"]), ([], 0))
        self.assertEqual([d["reason"] for d in r["dropped"]],
                         ["over max_chars for this role (budget 0)"])
        self.assertIn("None selected", ss.inject(r))


class Cut(unittest.TestCase):
    BODY = "# A\n" + "a" * 50 + "\n## B\n" + "b" * 50 + "\n## C\n" + "c" * 50

    def test_at_the_last_heading_that_fits(self):
        self.assertEqual(ss._cut(self.BODY, 100), self.BODY[:55])    # before "## B"
        self.assertEqual(ss._cut(self.BODY, 120), self.BODY[:111])   # before "## C"

    def test_then_at_the_last_blank_line_that_fits(self):
        body = "para one\n" + "x" * 50 + "\n\npara two\n" + "y" * 50   # no heading
        self.assertEqual(ss._cut(body, 80), body[:60])               # before the blank line

    def test_then_at_the_last_line_break_that_fits(self):
        body = "line one\n" + "x" * 60 + "\n" + "y" * 60             # no heading, no blank line
        self.assertEqual(ss._cut(body, 100), body[:70])              # after "x"*60

    def test_never_mid_line_even_when_no_break_fits(self):
        self.assertEqual(ss._cut("x" * 100, 40), "x" * 40)
        self.assertEqual(ss._cut("x" * 100, 100), "x" * 100)

    def test_whole_body_shorter_than_the_limit_is_returned_as_is(self):
        self.assertEqual(ss._cut("abc\ndef", 10), "abc\ndef")


class ShippedBudgets(unittest.TestCase):
    def test_shipped_rules_cap_implementer_and_evidence_collector_at_6000(self):
        by_role = SHIPPED["max_chars_by_role"]
        self.assertEqual(by_role["implementer"], 6000)
        self.assertEqual(by_role["evidence-collector"], 6000)
        self.assertEqual(by_role["mechanic"], 0)


if __name__ == "__main__":
    unittest.main()

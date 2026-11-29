"""Ranking fixtures for the skill selector: for a task (role, kind, paths, text,
flags) and a synthetic set of installed skills, select_skills.select() must pick
the same skills in the same order, drop the same ones for the same reason and
keep excluded skills out. It reads the SHIPPED skill-rules.json only (never the
user's personal or project rules) and never touches the real skill inventory,
so results are the same on every machine.

test_select_skills.py covers the CLI (--out, --inject, role budgets) with a
demo rule; this file covers the shipped rule set.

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

RULES = json.loads((PLUGIN / "skills" / "skill-selector" / "skill-rules.json").read_text(encoding="utf-8"))
CORPUS = json.loads((PLUGIN / "tests" / "fixtures" / "skill_ranking" / "cases.json").read_text(encoding="utf-8"))
SETTINGS = {"max_skills": RULES["max_skills"], "max_chars": RULES["max_chars"],
            "max_chars_by_role": {k.lower(): v for k, v in RULES["max_chars_by_role"].items()}}
ALL_SKILLS = sorted({r["skill"] for r in RULES["rules"]})


def installed(profile):
    if profile == "claude-code":
        return ALL_SKILLS
    if profile == "claude-app":
        return [n for n in ALL_SKILLS if not n.startswith("superpowers:")]
    if profile == "none":
        return []
    raise ValueError(profile)


def build_inventory(tmp, case):
    inv = {}
    for name in installed(case["installed"]):
        path = Path(tmp) / (name.replace(":", "__") + ".md")
        path.write_text("---\nname: x\n---\n" + "b" * case.get("body_chars", {}).get(name, 100), encoding="utf-8")
        inv[name] = path
    return inv


class SkillRanking(unittest.TestCase):
    def test_every_case_selects_the_expected_skills(self):
        for case in CORPUS["cases"]:
            with self.subTest(case=case["name"]), tempfile.TemporaryDirectory() as tmp:
                result = ss.select(case["task"], SETTINGS, RULES["rules"], build_inventory(tmp, case))
                self.assertEqual([s["skill"] for s in result["skills"]], case["expect_order"])
                self.assertEqual({d["skill"]: d["reason"] for d in result["dropped"]}, case["expect_dropped"])
                self.assertEqual(sorted(result["unresolved"]), case["expect_unresolved"])
                for name in case.get("expect_absent", []):
                    self.assertNotIn(name, [s["skill"] for s in result["skills"]])

    def test_never_more_than_max_skills(self):
        for case in CORPUS["cases"]:
            self.assertLessEqual(len(case["expect_order"]), RULES["max_skills"], case["name"])

    def test_selection_is_deterministic(self):
        case = next(c for c in CORPUS["cases"] if c["name"] == "max-skills-3-drops-the-rest")
        with tempfile.TemporaryDirectory() as tmp:
            inv = build_inventory(tmp, case)
            a = ss.select(case["task"], SETTINGS, RULES["rules"], inv)
            b = ss.select(case["task"], SETTINGS, RULES["rules"], inv)
            self.assertEqual(a, b)


SIZES = json.loads((PLUGIN / "tests" / "fixtures" / "skill_ranking" / "skill_sizes.json").read_text(encoding="utf-8"))["chars"]


def installed_sizes():
    """Body sizes of the rule skills installed on this machine (none on CI)."""
    try:
        inv = ss.inventory()
        return {n: len(ss._frontmatter(inv[n])[1]) for n in ALL_SKILLS if n in inv}
    except Exception:  # noqa: BLE001 - an unreadable local install must not fail the suite
        return {}


class RoleBudgets(unittest.TestCase):
    """A role's budget must deliver the skills its rules give it by name: since
    the first chosen skill is cut to the budget instead of dropped (a budget of
    0 still gives nothing), each such skill is delivered whole or cut on a task
    where that rule alone matches. test_skill_cap.py covers the cut itself."""

    def setUp(self):
        self.sizes = dict(SIZES, **installed_sizes())

    def named_for(self, role):
        return [r for r in RULES["rules"] if role in [x.lower() for x in r["when"].get("roles", [])]]

    def test_every_rule_skill_has_a_recorded_size(self):
        self.assertEqual(sorted(set(ALL_SKILLS) - set(SIZES)), [])

    @staticmethod
    def task_for(rule, role):
        """A task the rule alone matches: its own when groups as task fields."""
        w = rule["when"]
        return {"role": role, "kind": (w.get("kinds") or ["code"])[0], "paths": w.get("globs", []),
                "text": " ".join(w.get("keywords", [])) or "do the thing",
                "flags": {f: True for f in w.get("flags", [])}}

    def test_each_role_budget_delivers_every_skill_its_rules_name(self):
        for role, cap in SETTINGS["max_chars_by_role"].items():
            if cap <= 0:
                continue  # roles that get no skill text on purpose
            for r in self.named_for(role):
                with self.subTest(role=role, rule=r["id"]), tempfile.TemporaryDirectory() as tmp:
                    p = Path(tmp) / (r["skill"].replace(":", "__") + ".md")
                    p.write_text("---\nname: x\n---\n" + "b" * self.sizes[r["skill"]], encoding="utf-8")
                    result = ss.select(self.task_for(r, role), SETTINGS, [r], {r["skill"]: p})
                    self.assertEqual([s["skill"] for s in result["skills"]], [r["skill"]])
                    self.assertLessEqual(result["skills"][0]["chars"], cap,
                                         f"{r['skill']} ({self.sizes[r['skill']]} chars) was not given "
                                         f"within the {role} budget of {cap}")

    def test_the_default_rung_gets_debugging_cut_and_tdd_dropped(self):
        """The implementer's 6,000 budget no longer fits debugging and TDD
        together: the first chosen skill (debugging on a bugfix) is cut to the
        budget, and TDD no longer fits whole in what remains."""
        with tempfile.TemporaryDirectory() as tmp:
            inv = {}
            for n in ("superpowers:systematic-debugging", "superpowers:test-driven-development"):
                p = Path(tmp) / (n.replace(":", "__") + ".md")
                p.write_text("---\nname: x\n---\n" + "b" * self.sizes[n], encoding="utf-8")
                inv[n] = p
            task = {"role": "implementer", "kind": "code", "paths": [],
                    "text": "fix the crash when the queue is empty", "flags": {}}
            r = ss.select(task, SETTINGS, RULES["rules"], inv)
        self.assertEqual([s["skill"] for s in r["skills"]],
                         ["superpowers:systematic-debugging"])
        self.assertTrue(r["skills"][0]["truncated"])
        self.assertLessEqual(r["skills"][0]["chars"], SETTINGS["max_chars_by_role"]["implementer"])


if __name__ == "__main__":
    unittest.main()

"""session_summary.py: context per turn, cache-write share, the turn budget and
the price-weighted cost of every thread, plus first-pass acceptance per band.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests -p "test_session_summary.py"
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
LADDER = PLUGIN / "skills" / "orchestration-ladder" / "scripts"
sys.path.insert(0, str(LADDER))

import session_summary as ss  # noqa: E402

CLAUDE = {"task": "T1", "rung": "implementer", "agent": "feature-ladder:implementer",
          "model": "claude-sonnet-5-5", "turns": 4, "input": 1000, "cache_read": 8000,
          "cache_write": 2000, "output": 500, "total": 11500, "at": "2026-11-29T10:00:00+00:00"}
OPENROUTER = {"task": "T2", "rung": "implementer", "agent": "implementer (openrouter)",
              "model": "z-ai/glm-5.3-flash:nitro", "turns": 2, "input": 500, "cache_read": 1000,
              "cache_write": 500, "output": 300, "total": 2300, "at": "2026-11-29T10:05:00+00:00"}
HISTORY = [
    {"task": "T1", "slug": "maps", "verdict": "passed", "score": 5, "size": "M", "attempt": 1,
     "at": "2026-11-29T10:01:00+00:00"},
    {"task": "T2", "slug": "maps", "verdict": "failed", "score": 8, "size": "M", "attempt": 1,
     "at": "2026-11-29T10:06:00+00:00"},
    {"task": "T2", "slug": "maps", "verdict": "passed", "score": 8, "size": "M", "attempt": 2,
     "at": "2026-11-29T10:07:00+00:00"},
]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.fl = self.root / ".feature-ladder"
        (self.fl / "runs" / "maps").mkdir(parents=True)
        (self.fl / "run.json").write_text(json.dumps(
            {"active": True, "slug": "maps", "budget": {"size": "S", "workers": 1, "design": False}}),
            encoding="utf-8")

    def ledger(self, slug, rows):
        d = self.fl / "runs" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "usage.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def history(self, lines):
        d = self.fl / "evidence"
        d.mkdir(parents=True, exist_ok=True)
        (d / "history.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines), encoding="utf-8")

    def build(self, **kw):
        return ss.build(str(self.root), offline=True, **kw)


class PerThread(Base):
    def test_ctx_write_weighted_and_budget_from_a_history_line(self):
        self.ledger("maps", [CLAUDE, OPENROUTER])
        self.history(HISTORY)
        s = self.build()
        claude, orow = s["threads"]
        self.assertEqual(claude["ctx_per_turn"], 2000)          # int(8000 / 4)
        self.assertEqual(claude["write_share"], 0.182)          # 2000 / 11000, 3 places
        self.assertEqual(claude["weighted"], 6800)              # 1000 + 800 + 2500 + 2500
        self.assertEqual(claude["turn_budget"], 30)             # the history line says M: worker row
        self.assertEqual(orow["ctx_per_turn"], 500)
        self.assertEqual(orow["write_share"], 0.25)
        self.assertEqual(orow["weighted"], 2725)                # 500 + 100 + 625 + 1500
        self.assertEqual(s["features_weighted"], {"maps": 9525})

    def test_the_rendered_table_gains_the_three_columns_and_the_totals(self):
        self.ledger("maps", [CLAUDE, OPENROUTER])
        self.history(HISTORY)
        text = ss.render(self.build())
        self.assertIn("| Turns | Ctx/turn | Write % | Budget | Time |", text)
        self.assertIn("| 4 | 2,000 | 18% | 4/30 |", text)
        self.assertIn("Weighted tokens: maps 9,525", text)
        self.assertIn("First-pass acceptance: 4-6 1/1, 7-10 0/1", text)

    def test_the_budget_falls_back_to_run_json_and_unknown_stays_unknown(self):
        self.ledger("maps", [dict(CLAUDE, task="T9", turns=0, input=0, cache_read=0, cache_write=0,
                                  output=100, total=100)])
        self.ledger("other", [dict(OPENROUTER, task="X9", turns=3, input=0, cache_read=0,
                                   cache_write=0, output=100, total=100)])
        s = self.build(everything=True)
        maps, other = s["threads"]
        self.assertIsNone(maps["ctx_per_turn"])                 # turns 0
        self.assertIsNone(maps["write_share"])                  # no tokens at all
        self.assertEqual(maps["turn_budget"], 20)               # no history: run.json says S, worker row
        self.assertIsNone(other["turn_budget"])                 # run.json's slug is not "other"
        self.assertEqual(s["features_weighted"], {"maps": 500, "other": 500})
        text = ss.render(s)
        self.assertIn("| 0 | - | - | 0/20 |", text)
        self.assertIn("| 3 | 0 | - | - |", text)   # ctx 0 of 3 turns, no tokens for a share
        self.assertNotIn("First-pass acceptance", text)         # no history, nothing to report


class Acceptance(Base):
    def test_first_pass_per_band_over_the_same_scope(self):
        self.history(HISTORY + [
            {"task": "T3", "slug": "other", "verdict": "passed", "score": 2, "size": "S", "attempt": 1,
             "at": "2026-11-29T10:08:00+00:00"}])
        a = self.build()["acceptance"]                          # scope: the run.json fallback slug "maps"
        self.assertEqual(a["4-6"], {"cards": 1, "first_pass": 1})
        self.assertEqual(a["7-10"], {"cards": 1, "first_pass": 0})
        self.assertEqual(a["0-3"]["cards"], 0)                  # "other" is outside this scope
        self.assertEqual(a["unscored"], {"cards": 0, "first_pass": 0})
        a = self.build(everything=True)["acceptance"]
        self.assertEqual(a["0-3"], {"cards": 1, "first_pass": 1})
        self.assertEqual(a["4-6"], {"cards": 1, "first_pass": 1})
        self.assertEqual(a["7-10"], {"cards": 1, "first_pass": 0})


if __name__ == "__main__":
    unittest.main()

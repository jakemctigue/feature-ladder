"""run_cards.py: runs the cards and verifies them without the coordinator model."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "orchestration-ladder" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import run_cards  # noqa: E402

PACKET = "TASK T1 - done\nChanged: src/a.py:1-5, tests/test_a.py\nChecks run: pytest -> 0\nClaims: ok\n"


class Fake:
    """Scripted (code, stdout, stderr) per command kind; records every command."""

    def __init__(self, **script):
        self.script = {k: list(v) for k, v in script.items()}
        self.calls = []

    def __call__(self, cmd, cwd, timeout):
        self.calls.append(list(cmd))
        queue = self.script[Path(cmd[1]).stem]
        return queue.pop(0) if len(queue) > 1 else queue[0]

    def of(self, kind):
        return [c for c in self.calls if Path(c[1]).stem == kind]


class RunCardsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cards = self.root / "cards"
        self.cards.mkdir()

    def plan(self, cards, base="abc123"):
        out = []
        for c in cards:
            f = self.cards / (c["id"] + ".md")
            f.write_text("TASK %s: do it\n" % c["id"], encoding="utf-8")
            d = {"agent": "implementer", "runner": "external", "checks": ["pytest -q"], "scope": ["src/"],
                 "score": 6, "size": "S", "max_turns": 20, "no_bs": False}
            d.update(c)
            d["card_file"] = str(f)
            out.append(d)
        p = self.root / "plan.json"
        p.write_text(json.dumps({"base": base, "cards": out}), encoding="utf-8")
        return p

    def run_plan(self, plan, fake):
        buf = io.StringIO()
        with mock.patch.object(run_cards, "_call", fake), contextlib.redirect_stdout(buf):
            code = run_cards.main(["run", "--plan", str(plan), "--cwd", str(self.root)])
        return code, json.loads(buf.getvalue())

    def test_accepted_card(self):
        fake = Fake(external_worker=[(0, PACKET, "")],
                    verify=[(0, "ok\nevidence: .feature-ladder/evidence/T1.json\n", "")])
        code, out = self.run_plan(self.plan([{"id": "T1"}]), fake)
        self.assertEqual(code, 0)
        self.assertEqual(out["accepted"], 1)
        self.assertEqual(len(fake.of("external_worker")), 1)
        self.assertEqual(len(fake.of("verify")), 1)
        v = fake.of("verify")[0]
        for flag, value in (("--check", "pytest -q"), ("--scope", "src/"), ("--changed", "src/a.py"),
                            ("--changed", "tests/test_a.py"), ("--base", "abc123"), ("--score", "6"),
                            ("--size", "S")):
            self.assertIn(flag, v)
            self.assertEqual(v[v.index(value) - 1], flag)
        w = fake.of("external_worker")[0]
        self.assertEqual(w[2:4], ["run", "--card"])
        self.assertIn("--max-turns", w)
        card = out["cards"][0]
        self.assertEqual(card["status"], "accepted")
        self.assertEqual(card["evidence"], ".feature-ladder/evidence/T1.json")
        self.assertEqual(Path(card["packet"]).read_text(encoding="utf-8"), PACKET)
        self.assertNotIn("Claims", json.dumps(out))

    def test_a_later_card_is_verified_with_the_earlier_cards_scope_and_files(self):
        # Card 1's work is still in the checkout when card 2 is verified: without its
        # scope and claimed files, verify.py would call them outside scope.
        fake = Fake(external_worker=[(0, PACKET, ""), (0, "TASK T2 - done\nChanged: docs/b.md\nChecks run: x\n", "")],
                    verify=[(0, "ok", "")])
        code, out = self.run_plan(self.plan([{"id": "T1"}, {"id": "T2", "scope": ["docs/"]}]), fake)
        self.assertEqual((code, out["accepted"]), (0, 2))
        first, second = fake.of("verify")
        pairs = lambda v, flag: [v[i + 1] for i, a in enumerate(v) if a == flag]  # noqa: E731
        self.assertEqual(pairs(first, "--scope"), ["src/"])
        self.assertEqual(pairs(second, "--scope"), ["docs/", "src/"])
        self.assertEqual(pairs(second, "--changed"), ["docs/b.md", "src/a.py", "tests/test_a.py"])

    def test_accepted_on_redispatch(self):
        fake = Fake(external_worker=[(0, PACKET, "")],
                    verify=[(1, "x\n" * 3 + "FAILED test_boom\n", ""), (0, "ok", "")])
        code, out = self.run_plan(self.plan([{"id": "T1"}]), fake)
        self.assertEqual(code, 0)
        self.assertEqual(out["cards"][0]["attempts"], 2)
        second = fake.of("external_worker")[1]
        retry = Path(second[second.index("--card") + 1])
        self.assertTrue(retry.name.endswith("-retry.md"))
        text = retry.read_text(encoding="utf-8")
        self.assertIn("TASK T1: do it", text)
        self.assertIn("## Previous attempt failed", text)
        self.assertIn("FAILED test_boom", text)

    def test_fails_twice_and_next_card_runs(self):
        fail = "\n".join("line %d" % i for i in range(40))
        fake = Fake(external_worker=[(0, PACKET, "")], verify=[(1, fail, ""), (1, fail, ""), (0, "ok", "")])
        code, out = self.run_plan(self.plan([{"id": "T1"}, {"id": "T2"}]), fake)
        self.assertEqual(code, 1)
        self.assertEqual((out["accepted"], out["failed"]), (1, 1))
        c1 = out["cards"][0]
        self.assertEqual(c1["status"], "failed")
        self.assertLessEqual(len(c1["failure"].splitlines()), 15)
        self.assertIn("line 39", c1["failure"])
        self.assertEqual(out["cards"][1]["status"], "accepted")

    def test_external_exit_3_falls_back_to_plan_runner(self):
        fake = Fake(external_worker=[(3, "", "no key")], external_coordinator=[(0, PACKET, "")],
                    verify=[(0, "ok", "")])
        code, out = self.run_plan(self.plan([{"id": "T1"}]), fake)
        self.assertEqual(code, 0)
        card = out["cards"][0]
        self.assertTrue(card["fell_back"])
        self.assertEqual(card["runner_used"], "plan")
        c = fake.of("external_coordinator")[0]
        self.assertEqual(c[2], "dispatch")
        self.assertIn("implementer", c)
        self.assertEqual(len(fake.of("external_coordinator")), 1)

    def test_worker_exit_4_stops_plan(self):
        fake = Fake(external_worker=[(0, PACKET, ""), (4, "", "budget")], verify=[(0, "ok", "")])
        code, out = self.run_plan(self.plan([{"id": "T1"}, {"id": "T2"}, {"id": "T3"}]), fake)
        self.assertEqual(code, 4)
        self.assertEqual([c["status"] for c in out["cards"]], ["accepted", "not_run", "not_run"])
        self.assertEqual(out["not_run"], 2)
        self.assertEqual(len(fake.of("external_worker")), 2)

    def test_verify_usage_error_is_not_retried(self):
        fake = Fake(external_worker=[(0, PACKET, "")], verify=[(3, "usage: verify.py run ...\n", "")])
        code, out = self.run_plan(self.plan([{"id": "T1"}]), fake)
        self.assertEqual(code, 1)
        card = out["cards"][0]
        self.assertEqual((card["status"], card["attempts"]), ("failed", 1))
        self.assertIn("usage: verify.py", card["failure"])
        self.assertEqual(len(fake.of("external_worker")), 1)

    def test_card_without_checks_is_rejected_before_any_worker_runs(self):
        for checks in ([], None):
            fake = Fake(external_worker=[(0, PACKET, "")], verify=[(0, "ok", "")])
            plan = self.plan([{"id": "T1", "checks": checks}])
            if checks is None:
                data = json.loads(plan.read_text(encoding="utf-8"))
                del data["cards"][0]["checks"]
                plan.write_text(json.dumps(data), encoding="utf-8")
            err = io.StringIO()
            with mock.patch.object(run_cards, "_call", fake), contextlib.redirect_stderr(err), \
                    contextlib.redirect_stdout(io.StringIO()):
                code = run_cards.main(["run", "--plan", str(plan), "--cwd", str(self.root)])
            self.assertEqual(code, 2)
            self.assertIn("card T1: no checks", err.getvalue())
            self.assertEqual(fake.calls, [])

    def test_changed_parser(self):
        p = run_cards.changed_files
        self.assertEqual(p("x\nChanged: a.py:10-20 (new), b/c.py\nChecks run: t\n"), ["a.py", "b/c.py"])
        self.assertEqual(p("Changed:\n- a.py:3 added\n- `b.py` (edited)\nChecks run: t"), ["a.py", "b.py"])
        self.assertEqual(p("Changed: none\nChecks run: t"), [])
        self.assertEqual(p("Changed: unknown (no diff)\nChecks run: t"), [])
        self.assertEqual(p("Changed:\n- src/:\n  - src/a.py:1-4\n  - src/b.py\nChecks run: t"),
                         ["src/a.py", "src/b.py"])
        self.assertEqual(p("no section here"), [])

    def test_malformed_plan_exits_2(self):
        bad = self.root / "bad.json"
        for text in ("not json", "[]", '{"cards": []}', '{"cards": [{"id": "T1"}]}'):
            bad.write_text(text, encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                code = run_cards.main(["run", "--plan", str(bad), "--cwd", str(self.root)])
            self.assertEqual(code, 2, text)
            self.assertTrue(err.getvalue().strip())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(run_cards.main(["run", "--plan", str(self.root / "missing.json")]), 2)


class ChangedProse(unittest.TestCase):
    """What real workers write on the Changed: line (seen on a live GLM card)."""

    def test_none_with_a_prose_reason_is_no_claim(self):
        packet = "\n".join(["TASK L1 - done",
                            "Changed: none (read-only task; no files edited, created or deleted)",
                            "Checks run: x -> 0", ""])
        self.assertEqual(run_cards.changed_files(packet), [])

    def test_only_path_like_tokens_are_claims(self):
        packet = "\n".join(["TASK T1 - done", "Changed:", "- src/a.py:10-20 (new helper, tests)",
                            "- README.md regenerated by the script; nothing else, created or deleted",
                            "Checks run: x -> 0", ""])
        self.assertEqual(run_cards.changed_files(packet), ["src/a.py", "README.md"])


if __name__ == "__main__":
    unittest.main()

"""Tests for --no-bs: the mechanic tier on Silk Compute, only when the run asked for it.

- Off by default; on only for an active run whose switches carry no_bs (or
  FEATURE_LADDER_NO_BS=1), never from a saved providers.json preset.
- Silk is capped at the same tier as OpenRouter: DeepSeek V4.1 Flash 1017 Fast
  for T0 mechanic cards, nothing else. Every implementer card (small, medium or
  high) stays on Claude, with or without --no-bs; an explicit --model still works.
- The key comes from SILK_API_KEY, else the repo's .env; cost from /v1/balance.
- A model that is busy before doing any work hands the card to its fallback once;
  both busy means exit 3, so the card runs on its Claude rung. An account-wide
  concurrent_request_limit first retries the same model after a short wait.
- A card with no Silk model (implementer, implementer-high) exits 3; the cost is
  never negative.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import prompt_files as pf  # noqa: E402  (the prompt cores and their references)

PLUGIN = Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN / "skills" / "orchestration-ladder" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(PLUGIN / "skills" / "complexity-router" / "scripts"))

import external_worker as ew  # noqa: E402
import intake  # noqa: E402
import session_budget  # noqa: E402

# These tests start no real recall: a card run here must not reach this machine's Hindsight,
# and a budget level set in this machine's environment must not change the models under test.
os.environ["FEATURE_LADDER_RECALL"] = "off"
os.environ.pop("FEATURE_LADDER_BUDGET", None)

KIMI = "kimi-k3.1-pro-uncensored"  # no longer a default route: only an explicit --model names it
DS_FAST = "deepseek-v4.1-flash-1017-fast-uncensored"
GLM_FLASH = "glm-5.3-flash-uncensored"  # DS_FAST's busy fallback
CARD = "TASK T1: wire the map name\nScope: a.py\nDone when: pytest\n"
GOOD = json.dumps({"type": "result", "num_turns": 3, "usage": {},
                   "result": "TASK T1 - done\nChanged: a.py\nRetained: none - n/a"})
LIMIT = (1, "", 'API Error: 429 {"type":"error","error":{"type":"concurrent_request_limit","message":"8 in flight"}}')
BUSY = (1, "", 'API Error: 429 {"type":"error","error":{"type":"rate_limit_error","message":"The model is busy right now."}}')


class Temp(unittest.TestCase):
    def setUp(self):
        home = self.tmpdir()
        clean = {k: v for k, v in os.environ.items()
                 if k not in ("FEATURE_LADDER_NO_BS", "FEATURE_LADDER_WORKERS", "FEATURE_LADDER_WORKER_MODEL",
                              "SILK_API_KEY", "OPENROUTER_API_KEY")}
        clean.update(HOME=str(home), USERPROFILE=str(home))
        p = mock.patch.dict(os.environ, clean, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def tmpdir(self):
        d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        return d

    def repo(self, switches=None, active=True, providers=None):
        d = self.tmpdir()
        fl = d / ".feature-ladder"
        (fl / "runs" / "s").mkdir(parents=True)
        run = {"slug": "s", "active": active}
        if switches is not None:
            run["switches"] = switches
        (fl / "run.json").write_text(json.dumps(run), encoding="utf-8")
        if providers:
            (fl / "providers.json").write_text(json.dumps(providers), encoding="utf-8")
        return d


class Switch(Temp):
    def test_off_by_default_and_without_the_switch(self):
        for root in (self.repo(), self.repo(switches=["second_opinion"])):
            cfg = ew.load_config(str(root))
            self.assertFalse(cfg["no_bs"])
            self.assertEqual(cfg["openrouter"]["base_url"], "https://openrouter.ai/api")
            self.assertNotIn("reach", cfg["openrouter"])

    def test_a_saved_preset_cannot_turn_it_on(self):
        cfg = ew.load_config(str(self.repo(providers={"openrouter": {"preset": "no-bs"}})))
        self.assertFalse(cfg["no_bs"])
        self.assertEqual(cfg["openrouter"]["base_url"], "https://openrouter.ai/api")

    def test_the_run_switch_moves_the_tier_to_silk(self):
        cfg = ew.load_config(str(self.repo(switches=["no_bs"])))
        p = cfg["openrouter"]
        self.assertTrue(cfg["no_bs"])
        self.assertEqual(p["base_url"], "https://api.silkcompute.com")
        self.assertEqual(p["key_env"], "SILK_API_KEY")
        self.assertEqual(p["models"], {"mechanic": DS_FAST})  # the mechanic tier only
        self.assertNotIn("reach", p)

    def test_a_finished_run_does_not_keep_it(self):
        self.assertFalse(ew.load_config(str(self.repo(switches=["no_bs"], active=False)))["no_bs"])

    def test_env_turns_it_on_for_a_manual_run(self):
        with mock.patch.dict(os.environ, {"FEATURE_LADDER_NO_BS": "1"}):
            self.assertTrue(ew.load_config(str(self.repo()))["no_bs"])

    def test_the_run_limits_carry_over_and_a_silk_block_adjusts_a_tier(self):
        root = self.repo(switches=["no_bs"], providers={"openrouter": {"timeout": 540},
                                                         "silk": {"models": {"mechanic": "glm-5.3-flash-uncensored"}}})
        p = ew.load_config(str(root))["openrouter"]
        self.assertEqual(p["timeout"], 540)
        self.assertEqual(p["models"]["mechanic"], GLM_FLASH)
        self.assertNotIn("implementer-mid", p["models"])

    def test_workers_claude_gives_way_to_the_explicit_switch(self):
        root = self.repo(switches=["no_bs"], providers={"workers": "claude"})
        self.assertEqual(ew.load_config(str(root))["workers"], "auto")


class Tiers(Temp):
    def cfg(self):
        return ew.load_config(str(self.repo(switches=["no_bs"])))

    def test_only_the_mechanic_tier_has_a_silk_model(self):
        cfg = self.cfg()
        self.assertEqual(ew.model_for(cfg, "mechanic", score=2), DS_FAST)
        for score in (4, 5, 6, 7, "14", None):
            self.assertIsNone(ew.model_for(cfg, "implementer", "medium", score=score), score)
        self.assertIsNone(ew.model_for(cfg, "implementer", "high", score=16))
        self.assertIsNone(ew.model_for(cfg, "evidence-collector"))  # Silk never had a T1 model: Haiku

    def test_silk_takes_mechanic_cards_and_no_implementer_card(self):
        cfg = self.cfg()
        for score in (4, 6, 7, 10, 14):
            route = {"agent": "implementer", "effort": "medium", "provider": "claude", "score": score}
            self.assertFalse(ew.takes(cfg, route), score)
        self.assertFalse(ew.takes(cfg, {"agent": "implementer", "effort": "high", "provider": "claude", "score": 16}))
        self.assertFalse(ew.takes(cfg, {"agent": "senior-implementer", "effort": "medium", "provider": "claude",
                                        "score": 9}))
        self.assertTrue(ew.takes(cfg, {"agent": "mechanic", "effort": "low", "provider": "glm", "score": 1}))
        self.assertFalse(ew.takes(cfg, {"agent": "evidence-collector", "effort": "medium", "provider": "inkling"}))

    def test_without_the_switch_openrouter_takes_mechanic_and_evidence_only(self):
        cfg = ew.load_config(str(self.repo()))
        for score in (4, 6, 10):
            self.assertFalse(ew.takes(cfg, {"agent": "implementer", "effort": "medium", "provider": "claude",
                                            "score": score}), score)
        self.assertTrue(ew.takes(cfg, {"agent": "mechanic", "effort": "low", "provider": "glm", "score": 1}))
        self.assertTrue(ew.takes(cfg, {"agent": "evidence-collector", "effort": "medium", "provider": "inkling"}))
        # An explicit run of an implementer card on OpenRouter still finds its model.
        self.assertEqual(ew.model_for(cfg, "implementer", "medium", score=10), "z-ai/glm-5.3-flash:nitro")

    def test_busy_fallbacks_are_capable_models(self):
        cfg = self.cfg()
        self.assertEqual(cfg["openrouter"]["fallbacks"], {DS_FAST: GLM_FLASH})
        self.assertEqual(ew.fallback_for(cfg, DS_FAST), GLM_FLASH)
        self.assertNotIn("glm-5.3-uncensored", json.dumps(cfg["openrouter"]))  # text only
        self.assertNotIn("kimi", json.dumps(cfg["openrouter"]).lower())
        self.assertNotIn("hy4", json.dumps(cfg["openrouter"]).lower())

    def test_child_env_sets_the_window_instead_of_a_1m_model_id(self):
        cfg = self.cfg()
        env = ew.child_env(cfg, "k", DS_FAST)
        self.assertEqual(env["ANTHROPIC_BASE_URL"], "https://api.silkcompute.com")
        self.assertEqual(env["ANTHROPIC_MODEL"], DS_FAST)
        self.assertEqual(env["CLAUDE_CODE_MAX_CONTEXT_TOKENS"], "1048576")
        self.assertEqual(env["ANTHROPIC_AUTH_TOKEN"], "k")

    def test_runner_command_carries_the_score(self):
        cmd = intake.runner_command(Path("x") / "external_worker.py", Path("c") / "T1.md", "T1", "implementer", 9)
        self.assertTrue(cmd.endswith("--rung implementer --score 9"), cmd)

    def test_runner_command_carries_no_bs_when_asked(self):
        cmd = intake.runner_command(Path("x") / "external_worker.py", Path("c") / "T1.md", "T1", "implementer", 9,
                                    no_bs=True)
        self.assertTrue(cmd.endswith("--rung implementer --score 9 --no-bs"), cmd)


class AppCard(Temp):
    """The Claude app module: no hooks and often no run.json, so --no-bs rides on
    `intake.py card --no-bs` and on the runner command that card prints."""
    TASK = {"id": "T1", "kind": "code", "files": 6, "loc": 400, "modules": 2, "public_api": True,
            "paths": ["a.py"], "text": "wire the map name"}  # implementer/medium, score 7
    MECHANIC = {"id": "T1", "kind": "code", "files": 1, "loc": 20, "paths": ["a.py"],
                "text": "rename the constant"}  # mechanic, score 0
    SMALL = {"id": "T1", "kind": "code", "files": 3, "loc": 100, "modules": 2, "public_api": True, "no_tests": True,
             "paths": ["a.py"], "text": "add a flag"}  # implementer/medium, score 5 (6 with new_dependency)
    KEYS = {"SILK_API_KEY": "sk-test-key", "OPENROUTER_API_KEY": "or-test-key"}

    def card(self, root, *flags, task=None, env=None):
        out = io.StringIO()
        cwd = os.getcwd()
        os.chdir(root)
        try:
            with mock.patch.object(ew, "claude_bin", return_value="claude"), \
                    mock.patch.dict(os.environ, env if env is not None else {"SILK_API_KEY": "sk-test-key"}), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = intake.main(["card", *flags, json.dumps(task or self.TASK)])
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 0)
        return json.loads(out.getvalue().partition("\n\n")[0])

    def bare_repo(self):
        root = self.tmpdir()
        (root / ".git").mkdir()
        return root

    def test_card_no_bs_routes_a_mechanic_card_to_silk_without_a_run_file(self):
        r = self.card(self.bare_repo(), "--no-bs", task=self.MECHANIC)
        self.assertEqual((r["agent"], r["effort"], r["provider"]), ("mechanic", "low", "glm"))
        runner = r["runner"]
        self.assertEqual((runner["kind"], runner["provider"], runner["model"]), ("external", "silk", DS_FAST))
        self.assertEqual(runner["fallback"], GLM_FLASH)
        self.assertTrue(runner["command"].endswith("--score 0 --no-bs --max-turns 30"), runner["command"])

    def test_card_no_bs_keeps_an_implementer_card_on_a_claude_subagent(self):
        # Score 7 used to go to Silk (Kimi K3.1 Pro); no implementer card does now, even with the key present.
        r = self.card(self.bare_repo(), "--no-bs")
        self.assertEqual((r["agent"], r["effort"], r["score"], r["provider"]), ("implementer", "medium", 7, "claude"))
        self.assertEqual(r["runner"], {"kind": "subagent"})

    def test_with_both_keys_present_only_the_mechanic_card_goes_outside(self):
        # OpenRouter takes the mechanic card ...
        r = self.card(self.bare_repo(), task=self.MECHANIC, env=self.KEYS)
        self.assertEqual((r["runner"]["kind"], r["runner"]["provider"]), ("external", "openrouter"))
        self.assertEqual(r["runner"]["model"], "z-ai/glm-5.3-flash:nitro")
        # ... Silk takes it under --no-bs ...
        r = self.card(self.bare_repo(), "--no-bs", task=self.MECHANIC, env=self.KEYS)
        self.assertEqual((r["runner"]["kind"], r["runner"]["provider"], r["runner"]["model"]),
                         ("external", "silk", DS_FAST))
        # ... and no implementer card moves, small or medium, with or without --no-bs.
        for task, score in ((self.SMALL, 5), (dict(self.SMALL, new_dependency=True), 6), (self.TASK, 7)):
            for flags in ((), ("--no-bs",)):
                r = self.card(self.bare_repo(), *flags, task=task, env=self.KEYS)
                self.assertEqual((r["agent"], r["effort"], r["provider"], r["score"]),
                                 ("implementer", "medium", "claude", score), flags)
                self.assertEqual(r["runner"], {"kind": "subagent"}, (score, flags))

    def test_card_without_the_flag_stays_off_silk(self):
        for task in (self.TASK, self.MECHANIC):
            r = self.card(self.bare_repo(), task=task)
            self.assertNotEqual(r["runner"].get("provider"), "silk")
            self.assertNotIn("--no-bs", r["runner"].get("command", ""))

    def test_a_no_bs_run_file_puts_the_flag_on_the_command_too(self):
        r = self.card(self.repo(switches=["no_bs"]), task=self.MECHANIC)
        self.assertEqual(r["runner"]["model"], DS_FAST)
        self.assertTrue(r["runner"]["command"].endswith("--no-bs --max-turns 30"), r["runner"]["command"])
        self.assertEqual(self.card(self.repo(switches=["no_bs"]))["runner"], {"kind": "subagent"})

    def test_run_accepts_no_bs(self):
        args = ew.parse(["--card", "c.md", "--id", "T1", "--no-bs", "--score", "7"])
        self.assertIs(args["--no-bs"], True)
        self.assertEqual(args["--score"], "7")
        self.assertFalse(set(args) - ew.RUN_FLAGS)


class Intake(Temp):
    def test_apply_keeps_the_no_bs_switch_for_the_run(self):
        root = self.repo()
        prop = {"request": "add a thing", "slug": "x", "repo_root": str(root),
                "fields": {"files": 2, "loc": 40, "kind": "code"}}
        with mock.patch.object(intake, "session_status",
                               return_value={"budget": "S", "orchestrator": {"chosen": True}, "left": 2}):
            final = intake.apply(prop, {"switches": ["--no-bs", "second-opinion", "made-up"]})
        self.assertEqual(final["switches"], ["no_bs", "second_opinion"])


class Key(Temp):
    def test_the_key_is_read_from_the_repo_dotenv(self):
        root = self.repo(switches=["no_bs"])
        (root / ".env").write_text('OTHER=x\nexport SILK_API_KEY="sk-from-dotenv"\n', encoding="utf-8")
        cfg = ew.load_config(str(root))
        key, source = ew.get_key(cfg, str(root))
        self.assertEqual(key, "sk-from-dotenv")
        self.assertIn(".env", source)
        self.assertNotIn("sk-from-dotenv", source)
        with mock.patch.object(ew, "claude_bin", return_value="claude"):
            self.assertTrue(ew.available(cfg, str(root))[0])

    def test_the_environment_wins_over_dotenv(self):
        root = self.repo(switches=["no_bs"])
        (root / ".env").write_text("SILK_API_KEY=sk-file\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"SILK_API_KEY": "sk-env"}):
            self.assertEqual(ew.get_key(ew.load_config(str(root)), str(root)), ("sk-env", "env SILK_API_KEY"))

    def test_the_balance_meter_counts_spend_upwards(self):
        cfg = ew.load_config(str(self.repo(switches=["no_bs"])))
        with mock.patch.object(ew, "key_status", return_value={"valid": True, "balance_usd": 19.5}):
            self.assertEqual(ew.usage_usd(cfg, "k"), -19.5)  # balance 20.0 -> 19.5 reads as +0.5 spent


class Run(Temp):
    def setUp(self):
        super().setUp()
        self.waits = []

    def drive(self, children, args=None, usage=None, key="k", switches=("no_bs",), rung="mechanic"):
        root = self.repo(switches=list(switches))
        card = root / "card.md"
        card.write_text(CARD, encoding="utf-8")
        seen = []
        queue = list(children)

        def fake_spawn(cmd, cwd, env, card_text, timeout):
            seen.append(env["ANTHROPIC_MODEL"])
            return queue.pop(0)

        out = io.StringIO()
        with mock.patch.object(ew, "claude_bin", return_value="claude"), \
                mock.patch.object(ew, "get_key", return_value=(key, "test")), \
                mock.patch.object(ew, "usage_usd", side_effect=usage or [None, None]), \
                mock.patch.object(ew, "_sleep", side_effect=self.waits.append), \
                mock.patch.object(ew, "_spawn", side_effect=fake_spawn, create=True), \
                mock.patch.object(session_budget, "check", return_value=(True, "")), \
                mock.patch.object(session_budget, "status", return_value={"left": 2, "max": 4}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = ew.run({"--card": str(card), "--id": "T1", "--cwd": str(root), "--rung": rung,
                           **(args or {})})
        rec = json.loads((root / ".feature-ladder" / "evidence" / "T1-external.json").read_text(encoding="utf-8"))
        return code, seen, rec, out.getvalue()

    def test_a_mechanic_card_runs_on_deepseek_fast_via_silk(self):
        code, seen, rec, out = self.drive([(0, GOOD, "")], {"--score": "2"})
        self.assertEqual((code, seen), (0, [DS_FAST]))
        self.assertEqual((rec["model"], rec["provider"], rec["no_bs"]), (DS_FAST, "Silk Compute", True))
        self.assertIn(f"{DS_FAST} via Silk Compute", out)

    def test_the_run_flag_moves_a_mechanic_card_to_silk_without_a_run_switch(self):
        code, seen, rec, _ = self.drive([(0, GOOD, "")], {"--score": "2", "--no-bs": True}, switches=())
        self.assertEqual((code, seen), (0, [DS_FAST]))
        self.assertEqual((rec["provider"], rec["no_bs"]), ("Silk Compute", True))

    def test_a_busy_model_hands_the_card_to_its_fallback(self):
        code, seen, rec, out = self.drive([BUSY, (0, GOOD, "")], {"--score": "2"})
        self.assertEqual((code, seen), (0, [DS_FAST, GLM_FLASH]))
        self.assertEqual((rec["model"], rec["busy_models"]), (GLM_FLASH, [DS_FAST]))
        self.assertIn("fallback", out)

    def test_both_busy_means_exit_3_so_the_card_runs_on_claude(self):
        code, seen, rec, out = self.drive([BUSY, BUSY], {"--score": "2"})
        self.assertEqual((code, seen), (3, [DS_FAST, GLM_FLASH]))
        self.assertIn("TASK T1 - blocked", out)

    def test_busy_after_real_work_is_not_retried(self):
        worked = (1, json.dumps({"type": "result", "is_error": True, "num_turns": 6, "result": "API Error: 429"}), "")
        code, seen, _, _ = self.drive([worked], {"--score": "2"})
        self.assertEqual((code, seen), (1, [DS_FAST]))

    def test_a_pinned_model_gets_no_fallback(self):
        code, seen, _, _ = self.drive([BUSY], {"--score": "2", "--model": DS_FAST})
        self.assertEqual((code, seen), (3, [DS_FAST]))

    def test_a_concurrent_limit_retries_the_same_model_before_the_fallback(self):
        code, seen, rec, _ = self.drive([LIMIT, LIMIT, (0, GOOD, "")], {"--score": "2"})
        self.assertEqual((code, seen, self.waits), (0, [DS_FAST, DS_FAST, DS_FAST], [5, 10]))
        self.assertEqual((rec["model"], rec["busy_models"]), (DS_FAST, []))

    def test_a_still_busy_model_then_goes_down_the_chain_within_a_minute(self):
        code, seen, rec, _ = self.drive([LIMIT] * 4 + [(0, GOOD, "")], {"--score": "2"})
        self.assertEqual(seen, [DS_FAST] * 4 + [GLM_FLASH])
        self.assertEqual((code, rec["busy_models"]), (0, [DS_FAST]))
        self.assertEqual(self.waits, [5, 10, 15])
        self.assertLess(sum(self.waits), 60)

    def test_retry_after_is_honoured_up_to_a_cap(self):
        hint = (1, "", "API Error: 429 concurrent_request_limit retry-after: 7")
        long = (1, "", "API Error: 429 concurrent_request_limit Retry-After: 300")
        self.drive([hint, long, (0, GOOD, "")], {"--score": "2"})
        self.assertEqual(self.waits, [7, ew.MAX_WAIT])

    def test_under_capacity_falls_back_at_once(self):
        cap = (1, "", 'API Error: 503 {"error":{"type":"under_capacity"}}')
        code, seen, _, _ = self.drive([cap, (0, GOOD, "")], {"--score": "2"})
        self.assertEqual((code, seen, self.waits), (0, [DS_FAST, GLM_FLASH], []))

    def test_a_plain_rate_limit_falls_back_at_once(self):
        code, seen, _, _ = self.drive([BUSY, (0, GOOD, "")], {"--score": "2"})
        self.assertEqual((code, seen, self.waits), (0, [DS_FAST, GLM_FLASH], []))

    def test_a_pinned_model_still_retries_a_concurrent_limit(self):
        code, seen, _, _ = self.drive([LIMIT, (0, GOOD, "")], {"--score": "2", "--model": DS_FAST})
        self.assertEqual((code, seen, self.waits), (0, [DS_FAST, DS_FAST], [5]))

    def test_output_tokens_mean_work_was_done_so_nothing_is_retried(self):
        worked = (1, json.dumps({"type": "result", "is_error": True, "num_turns": 1,
                                 "usage": {"output_tokens": 40},
                                 "result": "API Error: 429 concurrent_request_limit"}), "")
        code, seen, _, _ = self.drive([worked], {"--score": "2"})
        self.assertEqual((code, seen, self.waits), (1, [DS_FAST], []))

    def test_an_explicit_model_still_runs_an_implementer_card_on_silk(self):
        # Only the defaults changed: a user who names a model on purpose still gets it.
        code, seen, rec, _ = self.drive([(0, GOOD, "")], {"--score": "9", "--model": KIMI}, rung="implementer")
        self.assertEqual((code, seen, rec["model"]), (0, [KIMI], KIMI))

    def test_implementer_cards_have_no_silk_model_and_exit_3(self):
        cfg = ew.load_config(str(self.repo(switches=["no_bs"])))
        self.assertIsNone(ew.model_for(cfg, "implementer", "high", score=16))
        self.assertIsNone(ew.model_for(cfg, "implementer", "medium", score=9))
        self.assertNotIn("implementer-high", cfg["openrouter"]["models"])
        self.assertNotIn("implementer", cfg["openrouter"]["models"])
        for rung in ("implementer-high", "implementer"):
            out = io.StringIO()
            root = self.repo(switches=["no_bs"])
            card = root / "card.md"
            card.write_text(CARD, encoding="utf-8")
            with mock.patch.object(ew, "claude_bin", return_value="claude"), \
                    mock.patch.object(ew, "get_key", return_value=("k", "test")), \
                    mock.patch.object(ew, "_spawn", side_effect=AssertionError("must not spawn"), create=True), \
                    contextlib.redirect_stdout(out):
                code = ew.run({"--card": str(card), "--id": "T1", "--cwd": str(root), "--rung": rung})
            self.assertEqual(code, 3, rung)
            self.assertIn("blocked", out.getvalue())

    def test_openrouter_keeps_its_implementer_high_model(self):
        cfg = ew.load_config(str(self.repo()))
        self.assertEqual(ew.model_for(cfg, "implementer", "high"), "z-ai/glm-5.3")

    def test_a_topped_up_balance_never_reports_a_negative_cost(self):
        _, _, rec, out = self.drive([(0, GOOD, "")], {"--score": "9"}, usage=[-5.0, -25.0])  # balance 5 -> 25
        self.assertIsNone(rec["openrouter_cost_usd"])
        self.assertIn("cost unknown", out)

    def test_a_balance_drop_is_printed_as_approximate(self):
        _, _, rec, out = self.drive([(0, GOOD, "")], {"--score": "9"}, usage=[-20.0, -19.5])
        self.assertEqual(rec["openrouter_cost_usd"], 0.5)
        self.assertIn("about $0.5000", out)
        self.assertIn("approximate", out)

    def test_a_failed_balance_read_reports_unknown(self):
        _, _, rec, out = self.drive([(0, GOOD, "")], {"--score": "9"}, usage=[-20.0, None])
        self.assertIsNone(rec["openrouter_cost_usd"])
        self.assertIn("cost unknown", out)

    def test_the_key_never_reaches_the_packet_or_the_evidence_file(self):
        key = "sk-silk-secret-1234567890"
        leaky = (0, json.dumps({"type": "result", "num_turns": 3, "usage": {},
                                "result": f"TASK T1 - done\nClaims: env says {key}\nRetained: none - n/a"}),
                 f"warning {key}")
        _, _, rec, out = self.drive([leaky], {"--score": "9"}, key=key)
        self.assertNotIn(key, out)
        self.assertNotIn(key, json.dumps(rec))


class Docs(Temp):
    def test_env_override_is_documented_as_a_manual_aid(self):
        workers = (PLUGIN / "commands" / "workers.md").read_text(encoding="utf-8")
        self.assertIn("FEATURE_LADDER_NO_BS", workers)

    def test_the_claude_app_module_has_the_switch(self):
        app = pf.all_refs()
        self.assertIn("intake.py card --no-bs", app)
        self.assertIn('"switches": ["no_bs"]', app)
        self.assertIn("SILK_API_KEY", app)
        self.assertIn("check --no-bs", app)
        self.assertNotIn("export FEATURE_LADDER_NO_BS", app)  # per card, never for the session

    def test_the_app_dispatches_by_runner_kind_not_provider(self):
        # The runner (`runner.kind`) decides how a card runs; the provider only says where the router would send it.
        app = pf.all_refs()
        self.assertNotIn("When the route's `provider` is `glm` and `runner.kind`", app)
        self.assertIn("When the route's `runner.kind` is `external`", app)

    def test_dotenv_order_is_repo_then_home(self):
        root = self.repo(switches=["no_bs"])
        (root / ".env").write_text("SILK_API_KEY=sk-repo\n", encoding="utf-8")
        home_env = Path.home() / ".claude" / "feature-ladder"
        home_env.mkdir(parents=True)
        (home_env / ".env").write_text("SILK_API_KEY=sk-home\n", encoding="utf-8")
        self.assertEqual(ew.dotenv_value("SILK_API_KEY", str(root))[0], "sk-repo")
        (root / ".env").unlink()
        self.assertEqual(ew.dotenv_value("SILK_API_KEY", str(root))[0], "sk-home")


if __name__ == "__main__":
    unittest.main()

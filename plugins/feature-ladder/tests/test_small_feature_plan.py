"""A small Firestore-write feature must plan as one cheap worker and nothing else.

Pins the ceilings behind the "at most ~4% of a week" target for the run that
used 17 agents / 470 turns: one implementer on Sonnet medium, at most
one mechanic, no domain expert, no second opinion, no Codex, no scribe, a
coordinator budget of at most 12 turns and a hard cap of at most 24. Also
covers the session subagent budget (S 1-2, M 3-4, L up to 8) and the spawn
hook that enforces it.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN = Path(__file__).resolve().parents[1]
ROUTER = PLUGIN / "skills" / "complexity-router" / "scripts"
LADDER = PLUGIN / "skills" / "orchestration-ladder" / "scripts"
sys.path.insert(0, str(ROUTER))
sys.path.insert(0, str(LADDER))

import intake  # noqa: E402
import route as router  # noqa: E402
import session_budget  # noqa: E402

REQUEST = "save the maps workflow status to firestore"
FABLE_OR_REVIEW = {"second-opinion", "deep-verifier", "architect-escalation", "ultra-investigator",
                   "codex-reviewer", "memory-scribe", "domain-expert", "domain-expert-high"}


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def make_repo(tmp):
    root = Path(tmp)
    git(root, "init", "-q")
    (root / "src").mkdir()
    (root / "src" / "maps_workflow.py").write_text("def status(db, wf):\n    return wf.state\n", encoding="utf-8")
    (root / "src" / "firestore_client.py").write_text("from google.cloud import firestore\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_maps_workflow.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (root / ".firebaserc").write_text(json.dumps({"projects": {"default": "bossforge-prod"}}), encoding="utf-8")
    git(root, "add", "-A")
    git(root, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "init")
    return root


def scoper_fields(scan, **over):
    """What a strict scoper settles for a one-function Firestore write."""
    fields = dict(scan["fields"])
    vals = {"kind": "code", "files": 2, "loc": 40, "modules": 1, "persistence": True, "irreversible": False,
            "cross_system": False, "security": False, "concurrency": False, "public_api": False,
            "new_dependency": False, "no_tests": False, "ambiguity": 1, "novelty": 0, "blast_radius": 1,
            "design_agreed": False}
    vals.update(over)
    for k, v in vals.items():
        fields[k] = {"value": v, "confidence": "high", "evidence": ["test fixture"]}
    return fields


class SmallFirestoreWrite(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(self.tmp.name)
        self.scan = intake.scan(REQUEST, str(self.root))

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, fields=None, decisions=None):
        prop = dict(self.scan, fields=fields or scoper_fields(self.scan))
        dec = intake.decide(prop)
        answers = {"decisions": decisions or {"session_agents": "Small (1-2 subagents)"}}
        return dec, intake.apply(prop, answers)

    def assert_one_cheap_worker(self, final, size="S"):
        r, b = final["route"], final["budget"]
        self.assertEqual(r["agent"], "implementer")
        self.assertEqual((r["model"], r["effort"]), ("sonnet", "medium"))
        self.assertEqual(r["provider"], "claude")  # every implementer card runs on Claude, small ones included
        self.assertEqual(r["size"], size)
        self.assertFalse(r["design_first"])
        # S: exactly one worker. M allows a second only for two independent file sets.
        self.assertEqual(b["workers"], 1 if size == "S" else 2)
        self.assertLessEqual(b["mechanic_max"], 1)
        for k in ("design", "codex", "adversarial", "scribe", "second_opinion", "fable", "independent_check"):
            self.assertFalse(b[k], k)
        self.assertLessEqual(b["coordinator_turns"], 12 if size == "S" else 20)
        self.assertFalse(final["codex"]["review"])

    def test_strict_scoper_plan_is_one_sonnet_medium_worker(self):
        dec, final = self.plan()
        self.assert_one_cheap_worker(final)
        self.assertIn(final["route"]["score"], (4, 5, 6))  # T2 small: Sonnet medium on Claude, no longer the GLM tier
        self.assertEqual(final["route"]["provider"], "claude")
        self.assertEqual(final["session_agents"], "S")
        self.assertEqual(final["outside_policy"], "all")  # informational since v1.11: the hook logs, never gates
        self.assertNotIn("outside_policy", [d["id"] for d in dec["decisions"]])  # no "Live changes" question

    def test_cautious_flags_still_plan_one_sonnet_medium_worker(self):
        # The scoper over-flags (cross_system, irreversible, a 3-file guess): size M by
        # score, still Sonnet medium, no design, no review, no Fable.
        fields = scoper_fields(self.scan, files=3, loc=80, modules=2, cross_system=True, irreversible=True)
        _, final = self.plan(fields)
        self.assert_one_cheap_worker(final, size="M")
        self.assertEqual(final["route"]["provider"], "claude")

    def test_short_request_is_not_a_hard_flag(self):
        self.assertLess(len(REQUEST.split()), 8)
        self.assertEqual(self.scan["fields"]["ambiguity"]["value"], 1)
        self.assertEqual(router.describe(REQUEST)["ambiguity"], 1)

    def test_hard_flag_adds_one_design_step_and_nothing_else(self):
        _, final = self.plan(scoper_fields(self.scan, ambiguity=2))
        r, b = final["route"], final["budget"]
        self.assertEqual(r["size"], "S")  # by score (7), not forced to L
        self.assertTrue(r["design_first"] and b["design"])
        self.assertEqual(r["agent"], "implementer")
        for k in ("codex", "scribe", "second_opinion", "fable"):
            self.assertFalse(b[k], k)

    def test_session_budget_is_asked_once_up_front(self):
        prop = dict(self.scan, fields=scoper_fields(self.scan))
        dec = intake.decide(prop)
        ids = [d["id"] for d in dec["decisions"]]
        self.assertEqual(ids[:2], ["orchestrator", "session_agents"])
        labels = " ".join(o["label"] for o in dec["decisions"][1]["options"])
        for want in ("1-2", "3-4", "up to 8"):
            self.assertIn(want, labels)
        # `intake.py apply` stores the answer; the next feature in the session is not asked again.
        pf, af = self.root / "p.json", self.root / "a.json"
        pf.write_text(json.dumps(prop), encoding="utf-8")
        af.write_text(json.dumps({"decisions": {"session_agents": "Medium (3-4 subagents)"}}), encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROUTER / "intake.py"), "apply", str(pf), str(af)],
                           cwd=str(self.root), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(session_budget.status(self.root)["max"], 4)
        dec2 = intake.decide(dict(self.scan, fields=scoper_fields(self.scan)))
        self.assertNotIn("session_agents", [d["id"] for d in dec2["decisions"]])

    def apply_cli(self, answers):
        prop = dict(self.scan, fields=scoper_fields(self.scan))
        pf, af = self.root / "p.json", self.root / "a.json"
        pf.write_text(json.dumps(prop), encoding="utf-8")
        af.write_text(json.dumps(answers), encoding="utf-8")
        r = subprocess.run([sys.executable, str(ROUTER / "intake.py"), "apply", str(pf), str(af)],
                           cwd=str(self.root), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def decision_ids(self, mode="default"):
        return [d["id"] for d in intake.decide(dict(self.scan, fields=scoper_fields(self.scan)), mode)["decisions"]]

    def options(self, ready, app=False):
        import external_worker
        with mock.patch.object(external_worker, "available", return_value=(ready, "no OPENROUTER_API_KEY")):
            dec = intake.decide(dict(self.scan, fields=scoper_fields(self.scan)), app=app)
        first = dec["decisions"][0]
        self.assertEqual(first["id"], "orchestrator")
        return first["options"]

    def test_opus_first_then_glm_and_fable_is_the_question_and_glm_says_when_openrouter_is_missing(self):
        want = ["Opus 5.5 xhigh (Recommended)", "GLM 5.3", "Fable 5.2"]
        opts = self.options(True)
        self.assertEqual([o["label"] for o in opts], want)
        self.assertNotIn("Unavailable", opts[1]["description"])
        opts = self.options(False)  # GLM stays offered; its description says it cannot run here
        self.assertEqual([o["label"] for o in opts], want)
        self.assertIn("Unavailable here (no OPENROUTER_API_KEY)", opts[1]["description"])
        self.assertIn("Opus 5.5 xhigh runs instead", opts[1]["description"])
        # The app: the conversation is the orchestrator, so it cannot be GLM (unchanged).
        self.assertEqual([o["label"] for o in self.options(True, app=True)], ["Opus 5.5 xhigh", "Fable 5.2"])

    def test_orchestrator_is_asked_up_front_once_per_session(self):
        self.assertEqual([o["label"] for o in self.options(True)],
                         ["Opus 5.5 xhigh (Recommended)", "GLM 5.3", "Fable 5.2"])
        final = self.apply_cli({"decisions": {"orchestrator": "Fable 5.2", "session_agents": "Small (1-2 subagents)"}})
        o = final["orchestrator"]
        self.assertEqual((o["key"], o["model"], o["model_id"], o["source"]), ("fable", "fable", "claude-fable-5-2", "asked"))
        self.assertEqual(session_budget.orchestrator(self.root)["key"], "fable")
        self.assertNotIn("orchestrator", self.decision_ids())      # not asked again in this session
        session_budget.save(self.root, {"started": "x", "spawned": []})  # what `new` / SessionStart does
        self.assertEqual(self.decision_ids()[0], "orchestrator")   # a new session asks again
        self.assertEqual(session_budget.orchestrator(self.root)["key"], "opus")

    def test_opus_is_the_answer_when_nothing_is_picked_and_glm_only_when_asked(self):
        self.assertNotIn("orchestrator", self.decision_ids("auto"))  # --auto asks nothing
        final = self.apply_cli({"decisions": {"session_agents": "Small"}})
        o = final["orchestrator"]
        self.assertEqual((o["key"], o["model_id"], o["model"], o["effort"], o["runner"], o["source"]),
                         ("opus", "claude-opus-5-5", "opus", "xhigh", "subagent", "default"))
        self.assertFalse(session_budget.orchestrator(self.root)["chosen"])  # nothing stored: still asked later
        self.assertEqual(self.decision_ids()[0], "orchestrator")
        # Answering Opus is stored like any answer.
        final = self.apply_cli({"decisions": {"orchestrator": "Opus 5.5 xhigh (Recommended)"}})
        self.assertEqual((final["orchestrator"]["key"], final["orchestrator"]["source"]), ("opus", "asked"))
        # GLM 5.3 is used only when it is picked: the question's answer, or the switch.
        final = self.apply_cli({"decisions": {"orchestrator": "GLM 5.3"}})
        o = final["orchestrator"]
        self.assertEqual((o["key"], o["model_id"], o["runner"], o["source"]),
                         ("glm", "z-ai/glm-5.3", "openrouter", "asked"))
        final = self.apply_cli({"orchestrator": "opus"})
        self.assertEqual((final["orchestrator"]["key"], final["orchestrator"]["runner"]), ("opus", "subagent"))
        final = self.apply_cli({"orchestrator": "glm"})
        self.assertEqual((final["orchestrator"]["key"], final["orchestrator"]["source"]), ("glm", "switch"))

    def test_orchestrator_switch_is_for_one_run_and_bad_values_are_refused(self):
        final = self.apply_cli({"orchestrator": "fable", "decisions": {"session_agents": "Small"}})
        self.assertEqual((final["orchestrator"]["key"], final["orchestrator"]["source"]), ("fable", "switch"))
        self.assertFalse(session_budget.orchestrator(self.root)["chosen"])
        with self.assertRaises(ValueError):
            intake.apply(dict(self.scan, fields=scoper_fields(self.scan)), {"orchestrator": "sonnet"})

    def test_orchestrator_switch_reaches_the_hook_without_a_run_file(self):
        # Not a git repo, or the hand-off before `start`: there is no run.json.
        self.assertFalse(session_budget.check(self.root, "coordinator", "fable")[0])
        self.apply_cli({"orchestrator": "fable", "decisions": {"session_agents": "Small"}})
        self.assertFalse((self.root / ".feature-ladder" / "run.json").exists())
        self.assertTrue(session_budget.check(self.root, "coordinator", "fable")[0])
        self.assertFalse(session_budget.orchestrator(self.root)["chosen"])  # still one run only
        self.apply_cli({"decisions": {"session_agents": "Small"}})          # the next run, no switch
        self.assertFalse(session_budget.check(self.root, "coordinator", "fable")[0])

    def test_router_never_picks_fable(self):
        for score_fields in ({}, {"files": 8, "loc": 400, "modules": 3, "security": True, "concurrency": True,
                                  "cross_system": True, "novelty": 3, "blast_radius": 3, "ambiguity": 3}):
            r = router.route(dict({"kind": "code"}, **score_fields))
            self.assertNotEqual(r["model"], "fable")
            self.assertNotEqual(r["agent"], "escalate")


class CoordinatorCeilings(unittest.TestCase):
    def front(self, name):
        text = (PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8")
        return text.split("---")[1]

    def test_coordinator_hard_cap_and_no_preloads(self):
        fm = self.front("coordinator")
        self.assertLessEqual(int(re.search(r"maxTurns:\s*(\d+)", fm).group(1)), 24)
        self.assertNotIn("skills:", fm)
        self.assertLessEqual(max(intake.COORDINATOR_TURNS.values()), 24)

    def test_scoper_has_no_preloads(self):
        self.assertNotIn("skills:", self.front("scoper"))


class SpawnHook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(self.tmp.name)
        (self.root / ".feature-ladder").mkdir()
        session_budget.set_size(self.root, "S")

    def tearDown(self):
        self.tmp.cleanup()

    def start_run(self, budget=None, switches=()):
        run = {"active": True, "slug": "maps", "budget": budget or {"size": "S", "workers": 1, "design": False},
               "switches": list(switches)}
        (self.root / ".feature-ladder" / "run.json").write_text(json.dumps(run), encoding="utf-8")

    def spawn(self, agent, model=None):
        payload = {"tool_name": "Agent", "cwd": str(self.root),
                   "tool_input": {"subagent_type": f"model-router:{agent}", "model": model, "prompt": "x"}}
        r = subprocess.run([sys.executable, str(LADDER / "session_budget.py"), "--pretooluse"],
                           input=json.dumps(payload), capture_output=True, text=True, timeout=60)
        return not r.stdout.strip(), r.stdout

    def test_feature_run_denies_reviews_scribes_experts_and_fable(self):
        self.start_run()
        for agent in sorted(FABLE_OR_REVIEW):
            ok, out = self.spawn(agent)
            self.assertFalse(ok, agent)
            self.assertIn("deny", out)
        ok, _ = self.spawn("general-purpose", model="fable")
        self.assertFalse(ok)
        self.assertEqual(session_budget.status(self.root)["used"], 0)

    def test_integrator_runs_only_after_two_coding_agents_and_once(self):
        self.start_run({"size": "M", "workers": 2, "design": False})
        session_budget.set_size(self.root, "L")
        ok, out = self.spawn("integrator", "fable")
        self.assertFalse(ok)
        self.assertIn("integrator", out)
        self.assertTrue(self.spawn("implementer", "sonnet")[0])
        self.assertFalse(self.spawn("integrator", "fable")[0])  # one coding agent is not an integration
        self.assertTrue(self.spawn("mechanic", "haiku")[0])
        self.assertTrue(self.spawn("integrator", "fable")[0])   # two different coding agents: Fable integrates
        self.assertFalse(self.spawn("integrator", "fable")[0])  # once per feature
        self.assertTrue(self.spawn("implementer", "sonnet")[0])  # the retry slot is still free: not a worker
        self.assertEqual(session_budget.status(self.root)["used"], 4)

    def test_one_worker_one_mechanic_and_the_coordinator_is_free(self):
        self.start_run()
        self.assertTrue(self.spawn("coordinator", "opus")[0])
        self.assertTrue(self.spawn("scoper", "sonnet")[0])
        self.assertTrue(self.spawn("implementer", "sonnet")[0])
        self.assertTrue(self.spawn("mechanic", "haiku")[0])
        self.assertFalse(self.spawn("mechanic", "haiku")[0])  # one mechanic per feature
        self.assertEqual(session_budget.status(self.root)["used"], 2)

    def test_coordinator_runs_on_fable_only_when_the_user_picked_it(self):
        self.start_run()
        self.assertTrue(self.spawn("coordinator", "opus")[0])
        ok, out = self.spawn("coordinator", "fable")
        self.assertFalse(ok)
        self.assertIn("orchestrator", out)
        session_budget.set_orchestrator(self.root, "Fable 5.2")     # the up-front answer
        self.assertTrue(self.spawn("coordinator", "fable")[0])
        self.assertFalse(self.spawn("general-purpose", model="fable")[0])  # workers still never get Fable
        session_budget.set_orchestrator(self.root, "opus")
        self.assertFalse(self.spawn("coordinator", "fable")[0])
        run = json.loads((self.root / ".feature-ladder" / "run.json").read_text(encoding="utf-8"))
        run["orchestrator"] = {"key": "fable"}                      # --orchestrator fable on this run
        (self.root / ".feature-ladder" / "run.json").write_text(json.dumps(run), encoding="utf-8")
        self.assertTrue(self.spawn("coordinator", "fable")[0])
        self.assertEqual(session_budget.status(self.root)["used"], 0)  # the coordinator is never counted

    def test_session_budget_is_a_hard_stop(self):
        self.start_run({"size": "M", "workers": 2, "design": False})
        self.assertTrue(self.spawn("implementer")[0])
        self.assertTrue(self.spawn("implementer")[0])
        ok, out = self.spawn("implementer")
        self.assertFalse(ok)
        self.assertIn("budget", out)

    def test_external_workers_count_too(self):
        self.start_run({"size": "M", "workers": 2, "design": False})
        self.assertTrue(session_budget.check(self.root, "implementer", "z-ai/glm-5.3-flash:nitro", via="external")[0])
        self.assertTrue(session_budget.check(self.root, "implementer", "z-ai/glm-5.3-flash:nitro", via="external")[0])
        self.assertFalse(session_budget.check(self.root, "mechanic", "z-ai/glm-5.3-flash:nitro", via="external")[0])

    def test_design_step_only_when_planned_and_switches_unlock_fable(self):
        self.start_run({"size": "M", "workers": 1, "design": True}, switches=["second_opinion"])
        session_budget.set_size(self.root, "L")
        self.assertTrue(self.spawn("domain-expert", "opus")[0])
        self.assertFalse(self.spawn("domain-expert", "opus")[0])
        self.assertTrue(self.spawn("second-opinion", "fable")[0])
        self.assertFalse(self.spawn("deep-verifier", "fable")[0])

    def test_wrap_runs_reviewer_and_scribe_outside_a_run(self):
        self.assertTrue(self.spawn("codex-reviewer", "haiku")[0])
        self.assertTrue(self.spawn("memory-scribe", "haiku")[0])
        self.assertFalse(self.spawn("implementer")[0])  # S = 2, spent

    def test_new_session_resets_the_budget(self):
        payload = json.dumps({"source": "startup", "session_id": "s2", "cwd": str(self.root)})
        env = {k: v for k, v in os.environ.items() if k != "FEATURE_LADDER_CHILD"}
        subprocess.run([sys.executable, str(LADDER / "session_budget.py"), "--session-start"],
                       input=payload, text=True, timeout=60, env=env)
        self.assertEqual(session_budget.status(self.root)["budget"], "unset")

    def test_external_child_session_does_not_reset_it(self):
        payload = json.dumps({"source": "startup", "session_id": "child", "cwd": str(self.root)})
        subprocess.run([sys.executable, str(LADDER / "session_budget.py"), "--session-start"],
                       input=payload, text=True, timeout=60, env=dict(os.environ, FEATURE_LADDER_CHILD="1"))
        self.assertEqual(session_budget.status(self.root)["budget"], "S")


class ProductionWritesRunAndAreLogged(unittest.TestCase):
    """Since v1.11 a production write is not gated: it runs, is recorded with
    review: pending, and no Fable verdict is ever requested for it."""

    def test_risky_write_runs_and_is_pending_review(self):
        from irreversible import gate
        run = {"active": True,
               "environments": {"production": ["bossforge-prod"], "nonproduction": []}}
        for switches in ([], ["second_opinion"]):
            run["switches"] = switches
            ok, reason, changed = gate("firebase firestore:delete /users --project bossforge-prod", run)
            self.assertTrue(ok, switches)
            self.assertEqual(reason, "")
            self.assertTrue(changed)
        actions = run["outside_actions"]
        self.assertEqual(len(actions), 2)
        self.assertEqual((actions[0]["tier"], actions[0]["environment"], actions[0]["review"]),
                         ("risky", "prod", "pending"))
        self.assertNotIn("VERDICT", json.dumps(run))


if __name__ == "__main__":
    unittest.main()

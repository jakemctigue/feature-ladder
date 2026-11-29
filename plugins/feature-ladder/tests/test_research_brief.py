"""The research brief: three parts, qualitative cost labels, no numbers in the cost section.

Run from the repo root:  python3 -m unittest discover -s plugins/feature-ladder/tests
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
ROUTER = PLUGIN / "skills" / "complexity-router" / "scripts"
sys.path.insert(0, str(ROUTER))
sys.path.insert(0, str(PLUGIN / "skills" / "orchestration-ladder" / "scripts"))

import brief  # noqa: E402
import route as router  # noqa: E402
import external_worker  # noqa: E402

REQUEST = "add  retry to the   upload client"


def fields(**over):
    base = {"kind": "code", "files": 2, "loc": 60, "modules": 1, "ambiguity": 1, "novelty": 1, "blast_radius": 1,
            "no_tests": False}
    base.update(over)
    return base


def data(request=REQUEST, **over):
    f = over.pop("fields", fields())
    d = {"request": request, "fields": f, "route": router.route(f),
         "candidate_files": ["src/upload.py", "tests/test_upload.py"],
         "test_command": "python -m unittest", "secrets": {"names": ["UPLOAD_API_KEY"]},
         "open_decisions": [{"id": "backoff", "question": "Which backoff?", "options": ["fixed", "exponential"]}],
         "switches": ["researcher"]}
    d.update(over)
    return d


def sections(md):
    parts = re.split(r"(?m)^## ", md)
    keys = {"What the feature": "1", "What it would": "2", "What to expect": "3"}
    return {keys[next(k for k in keys if p.startswith(k))]: p for p in parts[1:]}


class Labels(unittest.TestCase):
    def worker(self, f):
        route = router.route(f)
        return [r for r in brief.cost_rows(route, {"workers": 1}) if r[0].startswith("worker")][0], route

    def test_glm_row_is_low_and_bills_openrouter(self):
        (_, rung, label, bill), route = self.worker(fields(files=1, loc=20))
        self.assertEqual(route["provider"], "glm")
        self.assertEqual((label, bill), ("low token cost", "OpenRouter credits"))
        self.assertEqual(rung, "GLM Flash")

    def test_sonnet_medium_is_medium_on_claude_plan(self):
        (_, rung, label, bill), route = self.worker(fields(files=4, loc=150, persistence=True, modules=3))
        self.assertEqual((route["model"], route["effort"], route["size"]), ("sonnet", "medium", "M"))
        self.assertEqual((rung, label, bill), ("Sonnet medium", "medium token cost", "Claude plan"))

    def test_sonnet_high_and_opus_are_high(self):
        high = dict(files=9, loc=400, modules=3, persistence=True, security=True)
        for f in (fields(**high), fields(**high, concurrency=True, cross_system=True, irreversible=True,
                                         new_dependency=True, no_tests=True)):
            (_, _, label, bill), route = self.worker(f)
            self.assertEqual(label, "high token cost", route)
            self.assertEqual(bill, "Claude plan")

    def test_size_l_bumps_worker_one_label_capped_at_high(self):
        base = {"agent": "implementer", "model": "sonnet", "effort": "medium", "provider": "claude"}
        m = [r for r in brief.cost_rows(dict(base, size="M"), {}) if r[0].startswith("worker")][0]
        big = [r for r in brief.cost_rows(dict(base, size="L"), {}) if r[0].startswith("worker")][0]
        self.assertEqual((m[2], big[2]), ("medium token cost", "high token cost"))
        glm = dict(base, provider="glm", model="haiku", size="L")
        self.assertEqual([r for r in brief.cost_rows(glm, {}) if r[0].startswith("worker")][0][2],
                         "medium token cost")
        top = dict(base, model="opus", size="L")
        self.assertEqual([r for r in brief.cost_rows(top, {}) if r[0].startswith("worker")][0][2],
                         "high token cost")

    def test_plan_rows(self):
        route = dict(router.route(fields(files=9, loc=400, modules=3, persistence=True, security=True)))
        names = [r[0] for r in brief.cost_rows(route, {"workers": 4}, reviewer=True, evidence=True)]
        joined = " | ".join(names)
        for want in ("scout", "evidence collector", "coordinator", "worker", "integrator", "reviewer"):
            self.assertIn(want, joined)
        one = " | ".join(r[0] for r in brief.cost_rows(route, {"workers": 1}))
        self.assertNotIn("integrator", one)
        self.assertNotIn("reviewer", one)
        self.assertNotIn("evidence", one)


class SilkLabels(unittest.TestCase):
    """--no-bs labels: what the external worker really runs (external_worker.SILK)."""

    def test_brief_table_ids_match_external_worker_silk(self):
        self.assertEqual(brief.SILK_MODELS,
                         {t: external_worker.SILK["models"][t] for t in brief.SILK_MODELS})
        self.assertEqual(set(brief.SILK_MODELS), set(external_worker.SILK["models"]))  # the mechanic only, in both
        self.assertEqual(set(brief.SILK_LABELS), set(brief.SILK_MODELS.values()))

    def test_no_bs_labels_by_tier(self):
        mechanic = router.route(fields(files=1, loc=20))   # score 3, T0, provider glm
        small = router.route(fields())                     # score 5, small T2, provider claude
        mid = router.route(fields(persistence=True))       # score 7, T2
        high = router.route(fields(files=9, loc=400, modules=3, persistence=True, security=True))  # T3
        self.assertEqual(brief.silk_model(mechanic, True), "deepseek-v4.1-flash-1017-fast-uncensored")
        for r in (small, mid, high):
            self.assertIsNone(brief.silk_model(r, True), r["rung"])    # every implementer card keeps its Claude rung
        self.assertIsNone(brief.silk_model(mechanic, False))           # without --no-bs nothing changes

    def test_no_bs_uses_the_runner_model_the_intake_attached(self):
        r = router.route(fields(files=1, loc=20))
        r["runner"] = {"kind": "external", "model": external_worker.SILK["models"]["mechanic"]}
        self.assertEqual(brief.silk_model(r, True), "deepseek-v4.1-flash-1017-fast-uncensored")
        md = brief.make_brief(data(fields=fields(files=1, loc=20), route=r, no_bs=True))
        self.assertIn("Predicted rung: DeepSeek V4.1 Flash Fast (Silk);", md)

    def test_no_bs_changes_only_the_tier_labels(self):
        f = fields(files=1, loc=20)
        r = router.route(f)
        plain = brief.make_brief(data(fields=f, route=r)).splitlines()
        silk = brief.make_brief(data(fields=f, route=r, no_bs=True)).splitlines()
        self.assertEqual(len(plain), len(silk))
        changed = [(a, b) for a, b in zip(plain, silk) if a != b]
        self.assertEqual(changed, [
            ("| worker (mechanic) | GLM Flash | low token cost | OpenRouter credits |",
             "| worker (mechanic) | DeepSeek Flash Fast (Silk) | low token cost | OpenRouter credits |"),
            ("- Predicted rung: GLM Flash worker (falls back to Haiku low if the GLM tier is off); size S",
             "- Predicted rung: DeepSeek V4.1 Flash Fast (Silk); size S"),
        ])

    def test_no_bs_leaves_every_implementer_label_alone(self):
        for f in (fields(), fields(persistence=True)):
            r = router.route(f)
            self.assertEqual(brief.make_brief(data(fields=f, route=r)),
                             brief.make_brief(data(fields=f, route=r, no_bs=True)))

    def test_no_bs_cost_section_stays_digit_free(self):
        for f in (fields(files=1, loc=20), fields(), fields(persistence=True)):
            md = brief.make_brief(data(fields=f, route=router.route(f), no_bs=True))
            cost = sections(md)["2"]
            self.assertIsNone(re.search(r"\d", cost), cost)
            self.assertRegex(cost, r"(low|medium|high) token cost")


class Brief(unittest.TestCase):
    def test_cost_section_has_no_digits_and_only_labels(self):
        for f in (fields(), fields(files=1, loc=20), fields(files=9, loc=400, modules=3, persistence=True,
                                                            security=True, concurrency=True, cross_system=True,
                                                            irreversible=True, new_dependency=True)):
            md = brief.make_brief(data(fields=f, route=router.route(f), reviewer=True,
                                       external={"name": "libfoo", "notes": "v2 changes 3 APIs"},
                                       budget={"workers": 4}))
            cost = sections(md)["2"]
            self.assertIsNone(re.search(r"\d", cost), cost)
            for pct in ("%", "$", "token count", "turns"):
                self.assertNotIn(pct, cost)
            self.assertRegex(cost, r"(low|medium|high) token cost")

    def test_orchestrator_shows_without_digits_and_is_not_a_design_decision(self):
        f = fields()
        for orch, want in (({"key": "fable", "label": "Fable 5.2", "model": "fable", "effort": "medium"}, "Fable medium"),
                           ({"key": "opus", "label": "Opus 5.5 xhigh", "model": "opus", "effort": "xhigh"}, "Opus xhigh"),
                           ({"key": "glm", "label": "GLM 5.3", "model": "glm", "effort": "medium",
                             "runner": "openrouter"}, "GLM (OpenRouter)"),
                           (None, "Opus xhigh")):  # no pick: Opus 5.5 xhigh, the default coordinator
            md = brief.make_brief(data(fields=f, route=router.route(f), orchestrator=orch, open_decisions=[],
                                       decisions={"orchestrator": "Fable 5.2", "session_agents": "Small"}))
            cost = sections(md)["2"]
            self.assertIn(f"| coordinator | {want} |", cost)
            self.assertIsNone(re.search(r"\d", cost), cost)
            self.assertNotIn("orchestrator: Fable", md)

    def test_the_default_coordinator_is_on_the_claude_plan_and_glm_only_when_asked(self):
        route = router.route(fields())
        rows = {r[0]: r for r in brief.cost_rows(route, {"workers": 1})}
        self.assertEqual(rows["coordinator"][1:], ("Opus xhigh", "high token cost", "Claude plan"))
        glm = {"key": "glm", "model": "glm", "effort": "medium", "runner": "openrouter"}
        rows = {r[0]: r for r in brief.cost_rows(route, {"workers": 1}, orchestrator=glm)}
        self.assertEqual(rows["coordinator"][1:], ("GLM (OpenRouter)", "medium token cost", "OpenRouter credits"))

    def test_three_parts_in_order(self):
        md = brief.make_brief(data())
        heads = re.findall(r"(?m)^## (.*)$", md)
        self.assertEqual(heads, ["What the feature wants from the codebase", "What it would cost",
                                 "What to expect"])
        s1, s3 = sections(md)["1"], sections(md)["3"]
        for want in ("src/upload.py", "tests/test_upload.py", "python -m unittest", "UPLOAD_API_KEY",
                     "Which backoff?", "exponential"):
            self.assertIn(want, s1)
        for want in ("Predicted rung", "size", "verify.py", "review: pending", "--researcher"):
            self.assertIn(want, s3)

    def test_deterministic(self):
        self.assertEqual(brief.make_brief(data()), brief.make_brief(data()))

    def test_secret_values_never_present(self):
        value = "sk-live-9f8e7d6c5b4a"
        md = brief.make_brief(data(secrets={"names": ["UPLOAD_API_KEY"], "where": {"UPLOAD_API_KEY": "src/upload.py"},
                                            "values": {"UPLOAD_API_KEY": value}, "UPLOAD_API_KEY": value}))
        self.assertIn("UPLOAD_API_KEY", md)
        self.assertNotIn(value, md)
        self.assertNotIn("sk-live", md)

    def test_evidence_that_is_already_a_list_is_not_bulleted_twice(self):
        md = brief.make_brief(data(external={"name": "tenacity", "notes": "- Use tenacity retry\n* wrap the call\nplain line"}))
        self.assertNotIn("- - ", md)
        self.assertNotIn("- * ", md)
        for want in ("- Use tenacity retry", "- wrap the call", "- plain line"):
            self.assertIn(want, md)


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.addCleanup(self.tmp.cleanup)
        f = {k: {"value": v, "confidence": "low", "evidence": []} for k, v in fields().items()}
        self.prop = {"request": REQUEST, "slug": "retry-upload-client", "repo_root": str(self.root),
                     "candidate_files": ["src/upload.py"], "repo": {"test_command": "pytest"},
                     "fields": f, "open_decisions": []}
        self.pp = self.root / "p.json"
        self.pp.write_text(json.dumps(self.prop), encoding="utf-8")

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(ROUTER / "brief.py"), *args, "--cwd", str(self.root)],
                              capture_output=True, text=True, encoding="utf-8")

    def test_build_find_show_roundtrip(self):
        r = self.run_cli("build", "--proposal", str(self.pp), "--no-skills")
        self.assertEqual(r.returncode, 0, r.stderr)
        saved = self.root / ".feature-ladder" / "intake" / "retry-upload-client-brief.md"
        self.assertTrue(saved.is_file())
        self.assertEqual(saved.read_text(encoding="utf-8"), r.stdout)
        self.assertIn("ambiguity and blast radius", r.stdout)
        # a saved proposal sits next to the brief
        prop = saved.with_name("retry-upload-client-proposal.json")
        prop.write_text("{}", encoding="utf-8")
        f = self.run_cli("find", "  ADD".lower() + " retry to the upload   client")
        self.assertEqual(f.returncode, 0, f.stderr)
        self.assertEqual(Path(f.stdout.splitlines()[0]).resolve(), saved.resolve())
        self.assertEqual(Path(f.stdout.splitlines()[1]).resolve(), prop.resolve())
        s = self.run_cli("show", REQUEST)
        self.assertEqual(s.stdout, r.stdout)

    def test_find_misses_and_no_confirmed_intake_written(self):
        self.run_cli("build", "--proposal", str(self.pp), "--no-skills")
        self.assertNotEqual(self.run_cli("find", "something else entirely").returncode, 0)
        self.assertFalse((self.root / ".feature-ladder" / "intake" / "retry-upload-client.json").exists())

    def test_build_needs_input(self):
        self.assertEqual(self.run_cli("build").returncode, 1)

    def test_build_from_an_intake_without_a_route_still_selects_skills(self):
        conf = self.root / "i.json"
        conf.write_text(json.dumps({"request": REQUEST, "repo_root": str(self.root), "fields": fields(),
                                    "candidate_files": ["src/upload.py"]}), encoding="utf-8")
        r = self.run_cli("build", "--intake", str(conf))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("Predicted rung", r.stdout)

    def test_saved_brief_uses_lf_line_endings(self):
        self.run_cli("build", "--proposal", str(self.pp), "--no-skills")
        saved = self.root / ".feature-ladder" / "intake" / "retry-upload-client-brief.md"
        self.assertNotIn(b"\r", saved.read_bytes())

    def test_bad_input_gives_a_message_not_a_traceback(self):
        bad = self.root / "bad.json"
        bad.write_text(json.dumps({"request": REQUEST, "fields": ["nope"]}), encoding="utf-8")
        r = self.run_cli("build", "--proposal", str(bad), "--no-skills")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)

    def mechanic_proposal(self):
        """The same proposal with a mechanic-sized change (score 3): the only card Silk takes."""
        prop = json.loads(self.pp.read_text(encoding="utf-8"))
        for k, v in (("files", 1), ("loc", 20)):
            prop["fields"][k]["value"] = v
        path = self.root / "p-mechanic.json"
        path.write_text(json.dumps(prop), encoding="utf-8")
        return path, prop

    def test_build_no_bs_labels_the_silk_tier(self):
        pm, _ = self.mechanic_proposal()
        r = self.run_cli("build", "--proposal", str(pm), "--no-skills", "--no-bs")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Predicted rung: DeepSeek V4.1 Flash Fast (Silk);", r.stdout)  # a mechanic card, provider glm
        self.assertIn("DeepSeek Flash Fast (Silk)", r.stdout)
        plain = self.run_cli("build", "--proposal", str(pm), "--no-skills")
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertNotIn("Silk", plain.stdout)

    def test_build_no_bs_leaves_an_implementer_card_on_its_claude_rung(self):
        r = self.run_cli("build", "--proposal", str(self.pp), "--no-skills", "--no-bs")  # fields() scores 5
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Predicted rung: Sonnet medium (implementer);", r.stdout)
        self.assertNotIn("Silk", r.stdout)

    def test_build_no_bs_among_the_switches_labels_the_silk_tier(self):
        # /model-router:feature ... --researcher --no-bs passes it in --switches (step 3b).
        pm, _ = self.mechanic_proposal()
        r = self.run_cli("build", "--proposal", str(pm), "--no-skills", "--switches", "researcher,no-bs")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Predicted rung: DeepSeek V4.1 Flash Fast (Silk);", r.stdout)

    def test_a_confirmed_no_bs_intake_labels_the_silk_tier(self):
        pm, prop = self.mechanic_proposal()
        conf = dict(prop, fields={k: (v.get("value") if isinstance(v, dict) else v)
                                  for k, v in (prop.get("fields") or {}).items()},
                    switches=["no_bs"])
        ip = self.root / "intake.json"
        ip.write_text(json.dumps(conf), encoding="utf-8")
        r = self.run_cli("build", "--proposal", str(pm), "--intake", str(ip), "--no-skills")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(Silk)", r.stdout)


if __name__ == "__main__":
    unittest.main()

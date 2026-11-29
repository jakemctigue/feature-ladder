#!/usr/bin/env python3
"""
Run a feature's Task Cards and verify them, with no model in between.

The coordinator writes its cards and a plan, then makes ONE call to this
script (in the background). For each card, in order, it runs the worker
(external_worker.py for an "external" card, external_coordinator.py dispatch
for a "plan" card), verifies the result with verify.py, and on a failed first
attempt re-runs the card once with the failure appended. Only a short JSON
summary reaches the coordinator.

Usage
  run_cards.py run --plan PLAN.json [--cwd DIR] [--timeout SECONDS]

  PLAN.json: {"base": "<sha or null>",
              "cards": [{"id": "T1", "card_file": "<Task Card .md>",
                         "runner": "external" | "plan",
                         "agent": "implementer", "score": 6, "size": "S",
                         "max_turns": 30, "no_bs": false,
                         "checks": ["<cmd>", ...], "scope": ["<path>", ...]}]}

Per card: worker -> (exit 3 on an external card: once more as the plan runner,
`fell_back`) -> read the packet's Changed: section -> verify.py run. Verify
exit 0 is "accepted"; exit 1 or 2 (or a worker exit 1) on the first attempt
writes <card>-retry.md beside the card (the card plus a "Previous attempt
failed" section) and runs the card once more; a second failure is "failed" and
the next card still runs. Worker exit 4 (session budget spent) stops the plan:
that card and the rest are "not_run". Packets are saved under
<state dir>/packets/<id>.md.

Output: one JSON object on stdout and nothing else:
  {"accepted": n, "failed": n, "not_run": n,
   "cards": [{"id", "status", "attempts", "runner_used", "fell_back",
              "packet", "evidence", "failure"}]}

Exit codes
  0  every card accepted
  1  at least one card failed
  2  bad plan file or arguments (message on stderr)
  4  the plan stopped on the session budget
"""

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import ladder_state  # noqa: E402

RUN_FLAGS = {"--plan", "--cwd", "--timeout"}
DEFAULT_TIMEOUT = 3600
FAILURE_LINES = 15
RETRY_LINES = 30


def _call(cmd, cwd, timeout):
    """Run a command; return (exit code, stdout, stderr). Tests patch this."""
    try:
        p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return 1, "", f"timed out after {timeout}s"
    except OSError as e:
        return 1, "", f"could not start: {e}"
    return p.returncode, p.stdout or "", p.stderr or ""


def parse(argv):
    a, i = {}, 0
    while i < len(argv):
        if argv[i].startswith("--"):
            if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
                a[argv[i]] = argv[i + 1]
                i += 2
                continue
            a[argv[i]] = True
        i += 1
    return a


def safe_id(task_id):
    return "".join(c if c.isalnum() or c in "._-" else "_" for c in str(task_id)) or "task"


def tail(text, n):
    return "\n".join(str(text).strip("\n").splitlines()[-n:])


def changed_files(packet):
    """Paths named in the packet's Changed: section. Workers write prose there
    ("none (read-only task; no files edited, created or deleted)"), so only a
    token that looks like a path counts: it has a slash or a file extension.
    A section that opens with none/unknown is no claim at all."""
    m = re.search(r"^Changed:(.*?)(?=^Checks run:|\Z)", packet, re.M | re.S)
    if not m:
        return []
    text = m.group(1)
    if re.match(r"\s*(?:[-*]\s+)?(?:none|unknown)(?![\w./\-])", text, re.I):
        return []
    text = re.sub(r"\([^)]*\)", " ", text)
    out = []
    for token in re.split(r"[\s,;]+", text):
        if token.endswith(":"):  # a heading above a nested list ("src/:"), not a file
            continue
        path = re.split(r":\d", token.strip("`'\"*"), maxsplit=1)[0].rstrip(":.,;")
        if not path or path.lower() in ("none", "unknown"):
            continue
        if ("/" in path or "\\" in path or re.search(r"\.[A-Za-z0-9]{1,6}$", path)) and path not in out:
            out.append(path)
    return out


def load_plan(path):
    try:
        plan = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"cannot read plan {path}: {e}")
    if not isinstance(plan, dict) or not isinstance(plan.get("cards"), list) or not plan["cards"]:
        raise ValueError("plan must be an object with a non-empty 'cards' list")
    for i, c in enumerate(plan["cards"]):
        if not isinstance(c, dict) or not c.get("id") or not c.get("card_file"):
            raise ValueError(f"card {i} needs 'id' and 'card_file'")
        if c.get("runner") not in ("external", "plan"):
            raise ValueError(f"card {c['id']}: runner must be 'external' or 'plan'")
        for key in ("checks", "scope"):
            if not isinstance(c.get(key, []), list):
                raise ValueError(f"card {c['id']}: '{key}' must be a list")
        if not c.get("checks"):
            raise ValueError(f"card {c['id']}: no checks")
    return plan


def worker_cmd(card, runner, card_file):
    agent = card.get("agent") or "implementer"
    if runner == "external":
        cmd = [sys.executable, str(HERE / "external_worker.py"), "run", "--card", card_file,
               "--id", str(card["id"]), "--rung", agent]
        if card.get("score") is not None:
            cmd += ["--score", str(card["score"])]
        if card.get("max_turns") is not None:
            cmd += ["--max-turns", str(card["max_turns"])]
        if card.get("no_bs"):
            cmd.append("--no-bs")
        return cmd
    cmd = [sys.executable, str(HERE / "external_coordinator.py"), "dispatch", "--card", card_file,
           "--id", str(card["id"]), "--agent", agent]
    if card.get("max_turns") is not None:
        cmd += ["--max-turns", str(card["max_turns"])]
    return cmd


def verify_cmd(card, base, claimed, earlier=None):
    """`earlier` is what the cards before this one in the same plan were allowed
    to touch and said they changed. Their work is still in the checkout, so
    verify.py must count it as in scope and claimed, or every later card would
    fail on files it never touched."""
    earlier = earlier or {"scope": [], "changed": []}
    cmd = [sys.executable, str(HERE / "verify.py"), "run", "--id", str(card["id"])]
    for c in card.get("checks") or []:
        cmd += ["--check", c]
    for s in list(dict.fromkeys(list(card.get("scope") or []) + earlier["scope"])):
        cmd += ["--scope", s]
    for f in list(dict.fromkeys(list(claimed) + earlier["changed"])):
        cmd += ["--changed", f]
    if base:
        cmd += ["--base", str(base)]
    if card.get("score") is not None:
        cmd += ["--score", str(card["score"])]
    if card.get("size"):
        cmd += ["--size", str(card["size"])]
    return cmd


def evidence_in(text):
    m = re.search(r"[^\s'\"]*evidence[/\\][^\s'\"]+\.json", text)
    return m.group(0) if m else None


def write_retry(card_path, failure):
    retry = card_path.with_name(card_path.stem + "-retry.md")
    body = card_path.read_text(encoding="utf-8", errors="replace").rstrip("\n")
    retry.write_text(f"{body}\n\n## Previous attempt failed\n\n```\n{tail(failure, RETRY_LINES)}\n```\n",
                     encoding="utf-8")
    return retry


def run_card(card, base, cwd, timeout, packets, earlier=None):
    res = {"id": str(card["id"]), "status": "failed", "attempts": 0, "runner_used": card["runner"],
           "fell_back": False, "packet": None, "evidence": None, "failure": None}
    original = Path(card["card_file"])
    if not original.is_absolute():
        original = Path(cwd) / original
    card_file = original
    for attempt in (1, 2):
        res["attempts"] = attempt
        runner = card["runner"]
        code, out, err = _call(worker_cmd(card, runner, str(card_file)), cwd, timeout)
        if code == 3 and runner == "external":
            runner = "plan"
            res["fell_back"] = True
            code, out, err = _call(worker_cmd(card, runner, str(card_file)), cwd, timeout)
        res["runner_used"] = runner
        if code == 4:
            res.update(status="not_run", attempts=attempt - 1)
            return res
        packet = packets / (safe_id(card["id"]) + ".md")
        packet.parent.mkdir(parents=True, exist_ok=True)
        packet.write_text(out, encoding="utf-8")
        res["packet"] = str(packet)
        if code == 0:
            claimed = changed_files(out)
            if earlier is not None:  # the next card's verify sees this card's files too
                earlier["changed"] += [f for f in claimed if f not in earlier["changed"]]
            vcode, vout, verr = _call(verify_cmd(card, base, claimed, earlier), cwd, timeout)
            res["evidence"] = evidence_in(vout) or res["evidence"]
            if vcode == 0:
                res.update(status="accepted", failure=None)
                return res
            failing = vout if vout.strip() else verr
            if vcode not in (1, 2):  # a usage error or crash: another attempt cannot fix it
                res["failure"] = tail(failing, FAILURE_LINES)
                return res
        else:
            failing = f"worker exit {code}\n{err.strip()}\n{out.strip()}"
        res["failure"] = tail(failing, FAILURE_LINES)
        if attempt == 1:
            card_file = write_retry(original, failing)
    return res


def run(args):
    cwd = Path(args.get("--cwd") or ".").resolve()
    try:
        if not isinstance(args.get("--plan"), str):
            raise ValueError("run needs --plan PLAN.json")
        plan = load_plan(args["--plan"])
        for c in plan["cards"]:
            f = Path(c["card_file"])
            if not (f if f.is_absolute() else cwd / f).is_file():
                raise ValueError(f"card {c['id']}: card_file {c['card_file']} not found")
        timeout = float(args.get("--timeout") or DEFAULT_TIMEOUT)
    except ValueError as e:
        print(f"run_cards: {e}", file=sys.stderr)
        return 2
    packets = ladder_state.state_dir(ladder_state.state_root(cwd)) / "packets"
    results, stopped = [], False
    earlier = {"scope": [], "changed": []}  # what the cards already run may have left in the checkout
    for card in plan["cards"]:
        if stopped:
            results.append({"id": str(card["id"]), "status": "not_run", "attempts": 0,
                            "runner_used": card["runner"], "fell_back": False, "packet": None,
                            "evidence": None, "failure": None})
            continue
        r = run_card(card, plan.get("base"), cwd, timeout, packets, earlier)
        earlier["scope"] += [s for s in card.get("scope") or [] if s not in earlier["scope"]]
        stopped = r["status"] == "not_run"
        results.append(r)
    count = lambda s: sum(1 for r in results if r["status"] == s)  # noqa: E731
    summary = {"accepted": count("accepted"), "failed": count("failed"), "not_run": count("not_run"),
               "cards": results}
    print(json.dumps(summary, indent=2))
    if stopped:
        return 4
    return 1 if summary["failed"] else 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "run":
        args = parse(argv[1:])
        unknown = sorted(set(args) - RUN_FLAGS)
        if unknown:
            print(f"run_cards: unknown option {', '.join(unknown)} (run takes {', '.join(sorted(RUN_FLAGS))})",
                  file=sys.stderr)
            return 2
        return run(args)
    print(__doc__)
    return 2


if __name__ == "__main__":
    ladder_state.utf8_stdio()
    sys.exit(main(sys.argv[1:]))

# Hand-off (step 5 of commands/feature.md)

Build the hand-off prompt below (the text after `prompt=`). Switches are the
intake's `switches`. Secrets: the intake's `secrets.names` lists the Secret
Manager secrets the feature reads (names only). Then hand it off by the
confirmed intake's `orchestrator.runner`:

**`"runner": "openrouter"` (GLM 5.3, only when the user asked for it).** Write the prompt to
`.feature-ladder/runs/<slug>/coordinator-prompt.md` and run, with the Bash
tool's `run_in_background: true` (and its longest timeout, if it takes one;
the run can last longer than one foreground call):
```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/external_coordinator.py" run --prompt-file .feature-ladder/runs/<slug>/coordinator-prompt.md
```
You are notified when it exits; do not poll. Its stdout is the coordinator's
report plus one `external coordinator:` line (model, turns, cost). Exit 3
(no `claude` CLI, no OpenRouter key, a rejected key or no credits; nothing
ran): tell the user in one line that GLM 5.3 was unavailable and why, and
dispatch the Opus coordinator below with `model="opus"`, `effort="xhigh"`.
Exit 1: the coordinator failed or timed out; relay what it printed, and if
`pr_checkpoint.py status` shows the run still active, say so and offer
`finish` or `abort`.

**`"runner": "subagent"` (Opus 5.5 xhigh, the default, or Fable 5.2).** The coordinator's
`model` and `effort` are the confirmed intake's `orchestrator.model` and
`orchestrator.effort` (`fable` / `medium`, or `opus` / `xhigh`). Copy them
exactly; a hook denies a Fable coordinator the user did not pick.

```
Agent(
  subagent_type="model-router:coordinator",
  model="<orchestrator.model from the intake: fable | opus>",
  effort="<orchestrator.effort from the intake: medium | xhigh>",
  name="feature-coordinator",
  prompt="Feature request from the user: <request text>

Confirmed intake (binding): <path to .feature-ladder/intake/<slug>.json>
Budget: size <S|M|L> - <budget.shape>
Run branch: <branch from step 4, or 'none - not a git repo'>  Base: <base>  PRs: <enabled | disabled: reason>
Merge: <finish merges the stack and labels it review: pending | the user asked for --no-merge: finish with --no-merge>
Memory: recall with recall.py (it reuses the scout's .feature-ladder/intake/<slug>-recall.json, picks the bank and the project tags, and prints only the facts that bear on this feature); never set bank or tags by hand.
Switches ENABLED by the user: <second-opinion, escalate, ultra | none - no Fable rung but the integrator, no reviews>.
App context (only in a --brainstorm run; binding, settled with the user): <the intake's brainstorm.context, verbatim | none>
Secrets (Google Secret Manager, project <project>): <names, or 'none'>. Values never enter the transcript: workers run commands that need one through with_secrets.py.
Run to completion. Do not stop to ask the user anything: decide non-critical choices yourself, park critical design decisions in checkpoint PRs, and run the outside-repo steps the feature needs (the audit hook logs them with review: pending; there is no policy and no approve step).
Implement only this feature and its tests. Stay within the budget: it is the whole protocol. Recall once with recall.py and paste its memory line into every card. Run confidence.py card before each card and reshard once when it says so; confidence.py action before a risky or never-tier command. Build each Task Card with intake.py card. Dispatch the integrator (Fable) once if two or more different coding agents wrote code. Verify with verify.py. Queue memory with session_budget.py remember. Finish with pr_checkpoint.py finish. Report back with the path of .feature-ladder/runs/<slug>/FEATURE-REPORT.md, files changed, the exact passing check commands, the PR stack with each merge result, what is pending review, assumptions made, anything unverified."
)
```

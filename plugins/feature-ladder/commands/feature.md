---
description: "Add ONE feature with the orchestration ladder, atomically - just the code change and its tests. A Sonnet scout settles every routing variable; you answer only what is uncertain (and, once per session, which model orchestrates - Opus 5.5 xhigh, GLM 5.3 through OpenRouter or Fable 5.2 - and how many subagents the session may spawn); then one worker (Sonnet medium for most work, GLM 5.3 Flash only for mechanical patches) builds it on its own branch, the stack is merged and labelled review: pending, and what ran outside the repo is listed for you. Apart from an orchestrator you picked, Fable only integrates when two or more coding agents wrote code. No reviews, no scribes - those are /model-router:wrap at the end of the session. With --brainstorm, every application and architecture detail of the whole app is settled first, with as many questions as it takes (all before anything is built), the architecture is stored in Hindsight, and the app is split into features; at the end it offers to build them (one ladder run each) now or later. --from-brainstorm builds a concluded brainstorm's queue. Usage - /model-router:feature <description> [--auto] [--no-merge] [--orchestrator glm|fable|opus] [--brainstorm] [--from-brainstorm [app-slug] [feature-id]] [--researcher] [--no-bs] [--second-opinion] [--escalate] [--ultra]"
argument-hint: <feature description> [--auto] [--no-merge] [--orchestrator glm|fable|opus] [--brainstorm] [--from-brainstorm [app-slug] [feature-id]] [--researcher] [--no-bs] [--second-opinion] [--escalate] [--ultra]
---


Start a feature-ladder run for: $ARGUMENTS

You (this conversation) run the intake and the questions, then hand off. Do not
scope, design, or implement anything yourself. Use `python` instead of
`python3` if that is the interpreter on this machine. References are under
`${CLAUDE_PLUGIN_ROOT}/references/`; Read one only when its line says so. If this
session has no feature-ladder hooks (for example the Claude desktop app without
the plugin's hooks running), Read `no-hooks.md` first.

## 0. Switches

Separate the request text from these switches (`--brainstorm`, `--from-brainstorm`, `--no-bs`
are also `/model-router:brainstorm` and `/model-router:feature:nobs`).

| Switch | Effect |
|---|---|
| `--auto` | Ask nothing. Use the scout's values and the recommended option for every decision (the session budget defaults to Small; the orchestrator is Opus 5.5 xhigh unless `--orchestrator` says otherwise). |
| `--orchestrator glm\|fable\|opus` | Picks the coordinator's model for this run; the question is not asked. Read `orchestrator.md`. |
| `--no-merge` | Leave the PR stack open instead of merging it. By default `finish` merges the stack into your branch and labels it `review: pending`. |
| `--brainstorm` | Settle every app detail first, then build feature by feature. Read `brainstorm.md` (step 0b). |
| `--from-brainstorm [app-slug] [feature-id]` | Build a concluded brainstorm's queue; no request text, no questions. Read `brainstorm.md`, go to its step 6. |
| `--researcher` | Show a short research brief first, then continue without re-asking. Read `researcher.md` (step 3b). |
| `--no-bs` | Mechanic cards run on Silk Compute for this run (implementer cards stay on Claude). Read `no-bs.md`; add `no-bs` to `switches` in step 3. |
| `--second-opinion`, `--escalate`, `--ultra` | Allow Fable rungs. Read `fable-rungs.md` (also for `--codex`, `--adversarial`). |

Without these, the only Fable rung a run reaches on its own is the
`integrator`, and only when two or more different coding agents wrote code
for the feature. The coordinator runs on Fable only when the user picked
Fable 5.2 as the orchestrator (the up-front question or `--orchestrator
fable`); never pick it for them.

Everything else is detected: the branch to start from is the current one; PRs
open when there is a remote and the `gh` CLI, otherwise the same branches are
made locally; a saved intake for this exact request is reused (step 1).
Nothing in the run waits for you: deploys, data steps and the merge happen
when the feature needs them and are logged `review: pending` for you to look
at afterwards.

## 1. Intake (nothing is delegated before this finishes)

First check for a saved intake:
```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/complexity-router/scripts/intake.py" find "<request text>"
```
If it prints a path, that intake was confirmed by the user earlier
(`/model-router:scope`, or an aborted run): use it, tell the user in one line
"Reusing the intake you confirmed at <time>", and skip to step 4.

Otherwise dispatch the scout:
```
Agent(subagent_type="model-router:scoper", model="sonnet", effort="medium", name="feature-scoper",
      prompt="Feature request: <request text>\nMode: <auto | default>\nFollow your instructions exactly.")
```
(In a brainstorm run, step 0b adds an `App context: ...` block to this prompt.)

A request whose fields you can settle yourself may use ONE call instead of the scout:
`python3 ${CLAUDE_PLUGIN_ROOT}/skills/complexity-router/scripts/intake.py go "<request>" --fields '<json>' --paths <files>`.
It returns either the card (`fast: true`) or the questions to ask.

## 2. Ask (skip entirely with `--auto`)

Unless `--auto`, Read `ask.md` and follow it: it shows the scout's summary, asks the
`decisions` and `questions` with AskUserQuestion, and maps the answers back.

## 3. Confirm

Write `{"<field>": <value>, ..., "decisions": {"<id>": "<chosen label>"}, "switches": ["second-opinion", ...], "notes": [...]}`
(with `--auto` and no session budget yet, add `"decisions": {"session_agents": "Small"}`;
with `--orchestrator <glm|fable|opus>`, add `"orchestrator": "<glm|fable|opus>"` at the top level)
to `.feature-ladder/intake/<slug>-answers.json` and run:
```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/complexity-router/scripts/intake.py" apply .feature-ladder/intake/<slug>-proposal.json .feature-ladder/intake/<slug>-answers.json
```
It writes the confirmed intake to `.feature-ladder/intake/<slug>.json` and the
session's subagent budget and orchestrator. Tell the user in one line: the
orchestrator (`orchestrator.label`), the size and what it
means (`budget.shape`), the rung and where it runs (GLM, Silk with `--no-bs`, or Claude), the
subagents left in the session, whether the stack merges or stays open, and
"Running now; no more questions." (example: end of `ask.md`) If `budget.workers` is 0 the
session budget is spent: say so and stop. With `--researcher`, do step 3b
(`researcher.md`) now, then step 4 in the same turn.

## 4. Branch

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/pr_checkpoint.py" start --slug <slug> --workspace <include|stash from the intake> --intake .feature-ladder/intake/<slug>.json
```
Exit 2: not a git repo, continue without branches. Exit 1 with "a run is
active": read `branch.md`. Mention `pr_disabled_reason` in one line if PRs
are off, and relay any `warnings` line.

## 5. Hand off

Read `handoff.md` and follow it: it builds the coordinator's prompt and runs it
by the intake's `orchestrator.runner` (`openrouter` or `subagent`).

When the coordinator returns (either way), relay its report as-is, then one line pointing at
`.feature-ladder/runs/<slug>/FEATURE-REPORT.md` and one line listing what is labelled `review: pending`
(merged PRs, deploys, data steps) for the user to look at afterwards; if a
merge was refused by GitHub, say which PR and why. Last, run
```
python3 "${CLAUDE_PLUGIN_ROOT}/hooks/scripts/ledger.py" report
```
and show its table: it now includes the coordinator's own tokens, which the report written
during the run could not. Then run
```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/session_summary.py" --slug <slug>
```
and show its output verbatim: one row per thread of this feature (the
orchestrator and every worker) with what it cost, then what is left on the
OpenRouter account and the Hindsight status. Never leave it out and never
retype its numbers. End with one line:
"Subagents left this session: <left from session_budget.py status>. At the end of the session run `/model-router:wrap` (add `--review` for one Codex pass over everything)."

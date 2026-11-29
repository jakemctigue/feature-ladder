---
name: orchestration-ladder
description: "The feature-ladder operating protocol - atomic feature runs (one cheap worker, verify.py, a merged PR labelled review: pending), the session subagent budget, which rung does what, the GLM tier, the confidence surface that replaced the gates, the outside-repo audit log and the handoff contracts. Reviews, second opinions and memory happen once per session at /model-router:wrap. Reference; no agent preloads it."
---

# Orchestration ladder

A feature run implements the requested code change and its tests, nothing
else, with the fewest and cheapest agents that can do it, and it does not
wait for anyone: the work is merged and deployed when the feature calls for
it, labelled `review: pending`, and the user reviews it afterwards. Fable is
reached on the run's own initiative only to integrate the work of two or
more different coding agents; every other Fable rung needs a switch from the
user. The rules below are enforced by scripts and hooks, not by the
coordinator's judgment.

## The ladder

| Rung | Agent | Model / effort | Job |
|---|---|---|---|
| I | `scoper` | sonnet / medium | Intake before anything is delegated: every router variable with evidence, the decisions to ask |
| T0 | `mechanic` | GLM 5.3 Flash (OpenRouter), else haiku / low | Mechanical patches, docs drafts, fixtures; at most one per feature |
| T1 | `evidence-collector` | Inkling (OpenRouter, read only), else haiku / medium | Collect sources, extract claims |
| T2 | `implementer` | GLM 5.3 Flash for score <= 6, else **sonnet / medium** | Bounded coding and its tests: the default rung |
| T3 | `implementer` | sonnet / high | Bounded coding, harder |
| T4-T5 | `senior-implementer` | opus / medium or high | Difficult implementation under an agreed design |
| D | `domain-expert(-high)` | opus / medium or high | One design step, only on a hard flag |
| C | `coordinator` | GLM 5.3 through OpenRouter (`external_coordinator.py`), or fable when the user picked Fable 5.2 up front; opus / xhigh as the fallback | Confidence, card, dispatch, verify.py, accept, merge: 12-24 turns |
| FI | `integrator` | fable / medium | Once per feature, only after two or more different coding agents wrote code; coding tools (Read, Edit, Write, Bash, Glob, Grep) to reconcile seams, plus superpowers skills |
| F-Low/High/Extra/Ultra | `second-opinion`, `deep-verifier`, `architect-escalation`, `ultra-investigator` | fable | Only with `--second-opinion`, `--escalate`, `--ultra` |
| X | `codex-reviewer` | haiku / low driving OpenAI Codex | Only at `/model-router:wrap --review` |

## Flow

```
/model-router:feature "<request>"
  0. intake      scoper (Sonnet) settles the fields; ONE round of questions:
                 the session's subagent budget (first feature only), what is
                 uncertain and changes the model, open decisions
  1. coordinator recall.py (reuses the scout's; only relevant facts) ->
                 confidence.py card: proceed, or
                 reshard into smaller cards -> one Task Card each
                 (intake.py card: route + skills)
  2. worker      GLM or Sonnet medium does the change and its tests
  3. integrator  Fable, ONLY if >= 2 different coding agents wrote code:
                 finds the seams, integrates them itself, returns an Evidence Packet
  4. coordinator verify.py re-runs the checks (no model), queues memory
                 lines, pr_checkpoint.py finish: PR, label review: pending,
                 merge the stack
/model-router:wrap [--review] [--adversarial] [--second-opinion]
                 once at the end of the session: the reviews the user
                 scheduled, over the whole session (memory is also written
                 by a script when any session ends)
```

## Budgets (binding, enforced)

**Orchestrator**: asked once per coding session, first, and stored in
`.feature-ladder/session.json`: GLM 5.3 (the full model, through OpenRouter)
or Fable 5.2 runs the coordinator. `--orchestrator glm|fable|opus` answers it
for one run without asking; with no answer it is GLM 5.3. Opus 5.5 xhigh
takes GLM's place in the question when OpenRouter is not set up, and is the
fallback when `external_coordinator.py run` exits 3. The GLM coordinator is a
child `claude -p` on OpenRouter with no Agent tool; the Claude rungs it routes
to go through `external_coordinator.py dispatch` on the user's own sign-in,
under the same budget and spawn rules (`session_budget.check`). The spawn hook
denies a coordinator on Fable the user did not pick.

**Brainstorm** (`--brainstorm` only): before the intake, the scout settles
every application and architecture detail of the whole app, the user answers
one round of questions, and `brainstorm.py` queues the features in build
order. Each feature then runs as below, in `--auto` mode, with its `App:`
context on the card. No agent is added beyond the scout.

**Session**: asked once per coding session, stored in
`.feature-ladder/session.json`: Small 2 subagents, Medium 4, Large 8. The
scout and the coordinator are not counted; every other subagent and every
external GLM worker is. A new Claude Code session asks again.

**Feature** (`budget` in the confirmed intake, from the router's size):

| Size | Score | Workers | Coordinator turns |
|---|---|---|---|
| S | 0-9 | 1 | ~12 |
| M | 10-19 | 1, or 2 for two independent file sets | ~20 |
| L | 20+ | up to 4 | ~24 (the coordinator's maxTurns at every size) |

Every size: at most one mechanic, a design step only when `budget.design`
(a hard flag), no Codex, no memory agent, no check-runner, and no Fable rung but
the integrator (once, after two coding agents; it does not count as a
worker).

`scripts/session_budget.py` is a PreToolUse hook on Agent/Task. It denies a
spawn past the session budget, past the feature's workers (+1 retry, +1
design), a second mechanic or design step, the integrator before two coding
agents have returned (or a second integrator), and inside a run any
`codex-reviewer` or Fable rung the user did not enable. There is no memory
agent: memory is written by `memory_gate.py flush` at `/model-router:wrap`.
External workers check the same budget (`external_worker.py` exit 4).

## The confidence surface (what the gates became)

Read `orchestration-confidence.md` (this and the other `orchestration-*.md` files are in `${CLAUDE_PLUGIN_ROOT}/references/`) when you run or explain `confidence.py`: a number in [0, 1] and a mood; < 0.60 reshards a card once; it never blocks anything.

## The GLM tier (OpenRouter)

Read `orchestration-glm-tier.md` when a card's route has `provider: glm` or `inkling`, with `--no-bs` (Silk Compute), or when several OpenRouter cards run together through OpenClaude.

## Changes outside the repo: an audit log, not a gate

Read `orchestration-audit.md` for the tiers (mundane, risky, never, secret). Only a command that would print a secret value is denied: use `with_secrets.py`.

## Handoff contracts

Read `orchestration-contracts.md` for the Task Card, Evidence Packet, Integration verdict and Design Doc formats and the `with_secrets.py` rule.

## Acceptance without a model

Read `orchestration-acceptance.md` for the full `verify.py run` command line, timeouts and exit codes. Exit 0 green, 1 a check failed or would print a secret, 2 scope or claim mismatch; on exit 1 re-dispatch once, then one band up once, then `partial`.

## Memory

Read `orchestration-memory.md`. One `recall.py` call per feature; no `retain` during a run; lines are queued with `session_budget.py remember` and written by `memory_gate.py flush` (no model).

## Branches, checkpoint PRs and the merge

Read `orchestration-branches.md` when you use `pr_checkpoint.py` (`start`, `checkpoint`, `finish`, `abort`). `finish` merges the stack into the original base; a merge GitHub refuses is reported, never forced.

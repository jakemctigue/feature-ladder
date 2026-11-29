# feature-ladder

**An orchestration ladder for adding features to your applications with Claude
subagents.** A top-tier coordinator plans and verifies, but delegates
everything it can. Each task is sent to the cheapest model that can do it
correctly and given only the skills it needs. Both choices are made by
deterministic scripts, never by a model's mood. Project memory from
[Hindsight](https://github.com/vectorize-io/hindsight) carries lessons from
one feature to the next.

It works in **Claude Code** (as a plugin) and in the **Claude app** (as a skill).
Both use the same scripts and rules, pinned to the same release tag.

---

## At a glance

> **Every task goes to the cheapest model that can do it correctly.** One
> feature request, questions asked once, then a run to a merged PR. Scripts
> pick the model, the effort and the skills; the bulk of the work lands on
> Sonnet medium, GLM 5.3 Flash takes only mechanical patches and evidence
> collection, and Opus 5.5 coordinates.

| 14 | 0.60 | 24 | 2 · 4 · 8 | 1 | 0 |
|:---:|:---:|:---:|:---:|:---:|:---:|
| agents (13 rungs + scoper) | confidence to proceed | coordinator turns, hard cap | session subagent budget S · M · L | recall, card and worker per small feature | model tokens in routing, skills, verify and merge |

### One feature run

```mermaid
flowchart LR
    A["0 · Intake<br/>Sonnet scout, ask once"] --> O["Coordinator<br/>Opus 5.5 xhigh<br/>(or GLM 5.3 or Fable 5.2, your pick)"]
    O --> B["1 · Recall<br/>recall.py: one Hindsight recall,<br/>only relevant facts, no model"]
    B --> C["2 · Card<br/>confidence.py sizes it,<br/>intake.py routes it"]
    C -- "&lt; 0.60" --> R["Reshard into<br/>smaller cards"]
    R --> D
    C -- "≥ 0.60" --> D["3 · Worker<br/>Sonnet medium<br/>(GLM 5.3 Flash for mechanical patches)"]
    D -- "2+ coding agents" --> E["4 · Fable integrator<br/>reconciles the seams"]
    D -- "one worker" --> F
    E --> F["5 · verify.py<br/>re-runs checks, no model"]
    F --> G["6 · Finish<br/>report, merge stack,<br/>review: pending"]
    G -. "session ends" .-> M["memory flush<br/>script, no model"]
    G -. "end of session" .-> W["/model-router:wrap<br/>ledger, reviews if asked"]
```

For a whole app, `--brainstorm` puts one step in front: every application and
architecture detail is settled with as many questions as it takes (a first
round, then follow-up rounds while details are open, all before anything is
built), the architecture is stored in Hindsight, the app is split into
features in build order, and each feature then takes the run above.
`--from-brainstorm` builds a concluded brainstorm's queue later without
re-typing anything.

```mermaid
flowchart LR
    S["Brainstorm<br/>scout settles every detail"] --> Q["Ask<br/>no cap on questions"]
    Q --> F{"details open or<br/>newly needed?"}
    F -- "yes, up to 3 rounds" --> Q
    F -- "no" --> H["brainstorm.py remember<br/>architecture to Hindsight"]
    H --> P{"Pass it to the<br/>implementer now?"}
    P -- "every feature / the first" --> N["Feature queue<br/>same path as --from-brainstorm"]
    P -- "not now" --> L["later:<br/>/model-router:feature --from-brainstorm"]
    L --> N
    N --> R["one atomic run per feature"]
```

### The ladder

🟩 GLM 5.3 / 5.3 Flash, Inkling (OpenRouter) · 🟢 Haiku · 🟦 Sonnet 5.5 · 🟪 Opus 5.5 · 🟧 Fable 5.2 · ⬜ Codex

| Rung | Agent | Model · effort | Job |
|---|---|---|---|
| C | `coordinator` | 🟪 Opus · xhigh by default; 🟩 GLM 5.3 (OpenRouter) or 🟧 Fable 5.2 when you pick it up front | Confidence, card, dispatch, verify, accept, merge (12–24 turns) |
| T4–T5 | `senior-implementer` | 🟪 Opus · medium–high | Difficult implementation under an agreed design |
| D | `domain-expert` | 🟪 Opus · medium–high | One design step, only on a hard flag |
| T3 | `implementer` | 🟦 Sonnet · high | Bounded coding, harder |
| **T2** | **`implementer`** (default) | **🟦 Sonnet · medium** | **Bounded coding and its tests, score 4–14** |
| T1 | `evidence-collector` | 🟩 Inkling, else Haiku · medium | Current sources and claims, read only |
| **T0** | **`mechanic`** | **🟩 GLM Flash, else Haiku** | **Mechanical patches, docs, fixtures; at most one per feature** |
| I | `scoper` | 🟦 Sonnet · medium | Intake scout, not counted against the budget |

Bold rungs are where most of the work is meant to land. **Fable stays off the
ladder:** the router never returns it. The 🟧 `integrator` runs only when two
or more different coding agents wrote code for one feature; `second-opinion`,
`deep-verifier`, `architect-escalation` and `ultra-investigator` need
`--second-opinion`, `--escalate` or `--ultra`. ⬜ `codex-reviewer` runs once
per session at `wrap --review`. `--no-bs` moves the 🟩 `mechanic` rung to
Silk Compute for one run (DeepSeek V4.1 Flash 1017 Fast); implementer cards
never leave Claude, in Claude Code and the Claude app alike.

### Routing bands, to scale

`route.py` turns complexity points into a rung (one character per point):

```text
points  0   4          15   20  24+
        ▁▁▁▁▄▄▄▄▄▄▄▄▄▄▄▅▅▅▅▅▇▇▇▇██████→
        T0  Sonnet      Sonnet Opus Opus
            medium      high   med  high
```

A short request is not an ambiguous one; a hard flag adds one design step and
never changes the size; 23 golden cases pin every route.

### Budgets

| Session (asked once, with the orchestrator: Opus 5.5, GLM 5.3 or Fable 5.2) | Subagents |
|---|---|
| Small | `■■□□□□□□` 1–2 |
| Medium | `■■■■□□□□` 3–4 |
| Large | `■■■■■■■■` up to 8 |

| Feature | Score | Workers | Coordinator turns |
|---|---|---|---|
| S | 0–9 | 1 | ~12 |
| M | 10–19 | 1–2 | ~20 |
| L | 20+ | ≤ 4 | 24 cap |

A spawn hook denies any subagent past the session budget.

### Confidence surface

```text
0.05                   L .55  M .65   S .75                 0.98
 floor                    ▼     ▼       ▼                    cap
 ├────────── reshard ────────────┼─────────── proceed ─────────┤
                     never .50  0.60   mundane .72
                     risky .55  threshold
```

The saved recall is scored for sentiment (lexicon, or Jev through OpenRouter),
weighted by how closely each fact touches the card's files, and read as a mood:
`unknown`, `wary`, `steady` or `confident`. Size prior + ¼ sentiment − pitfalls
± checks. Below 0.60 the card is split into smaller cards, once per feature.
Advice, never a block.

### What a GLM worker is handed

`external_worker.py run` prepares the card for the child `claude -p` pointed at
OpenRouter (example card; `+` lines are added by the runner):

```diff
  Task:   rename the rate-limit key in the docs and fixtures
  Rung:   T0 mechanic · glm · low
  Scope:  docs/limits.md, tests/fixtures/limits.json
+ Memory: [convention] limits live in config/limits.ts
+ Bounds: max turns 30 · timeout 900s · edit only Scope · session budget 2 of 4 left
+ Packet: Evidence Packet template (checks run, output verbatim, memory candidates)
```

### Outside the repo: an audit log, not a gate

| Tier | Examples | Outcome |
|---|---|---|
| mundane | emulator, staging, `firebase deploy`, index builds, dry runs | ✅ runs, logged |
| risky | production deletes, imports, destructive SQL, backfills | 🟡 runs, `review: pending` |
| never | former never-list: push base branch, delete project or backups | 🟡 runs, `review: pending`, named first |
| secret | anything that would print a secret value | ⛔ refused; use `with_secrets.py` |

### Merge on finish

```mermaid
flowchart BT
    P2["feature-ladder/rate-limit-pt2<br/>review: pending"] -- "retargeted, then merged" --> P1["feature-ladder/rate-limit<br/>review: pending"]
    P1 -- "merged" --> M["main (gets both)"]
```

Every entry of the stack lands on the original base; `--no-merge` holds it. A
refused entry stops the merge and is reported. Nothing is forced.

### Memory and the end of the session

| Hindsight memory: in every mode, only what is relevant | `/model-router:wrap` |
|---|---|
| One bank per repository; project tags, untagged memories excluded | Always: memory flush, close the budget, print the ledger |
| `recall.py`: one recall per feature, only facts naming the work's files or words; stale and duplicates dropped, ≤ 5, plus ≤ 4 stored architecture decisions in the feature's area | `--review`: Codex, read-only, low findings dropped by script |
| A brainstorm's architecture: one `arch:<detail>` decision per detail, written once, outside the session cap | |
| No writes during a run; workers list `[kind] fact` candidates | `--adversarial`: Codex attack tests in their own folder |
| Gate: one fact, 25–280 chars, a real path or identifier | `--second-opinion`: one Fable answer to one open point |
| Flushed verbatim by a script when a session ends (or at `wrap`), no scribe | Report, don't loop: each bug becomes its own feature |

### The scripts that decide

| Script | Decides |
|---|---|
| `intake.py` | Repo scan, which questions to ask, card routing |
| `route.py` | Complexity points → rung, model, effort |
| `select_skills.py` | At most 3 skills per worker, within a per-role budget; `--scan` rescans what is installed |
| `confidence.py` | Recall sentiment surface → proceed or reshard |
| `session_budget.py` | S / M / L subagent budget, charged per spawn; the session's orchestrator |
| `external_worker.py` | Mechanic (GLM or Jev) and Inkling (T1) cards through OpenRouter; Silk Compute for mechanic cards with `--no-bs` |
| `external_coordinator.py` | Runs the GLM 5.3 coordinator through OpenRouter, when you pick GLM; dispatches the Claude rungs it routes to on your own sign-in |
| `openclaude_runner.py` | Many OpenRouter agents at once through OpenClaude: a fanout of cards, or a team lead with an Agent tool |
| `verify.py` | Re-runs Done-when checks, flags out-of-scope files |
| `pr_checkpoint.py` | Branches, checkpoint PRs, labelled merge |
| `irreversible.py` | Outside-repo audit tiers |
| `ledger.py` | Tokens per rung and model |
| `recall.py` | The one recall per feature; keeps only the facts that bear on the work |
| `memory_gate.py` | Recall scope, gated queue, flush when a session ends |
| `brief.py` | Research brief: cost label per agent, no build |

The details of each part follow below.

Workers run each Done-when check through `quiet.py -- "<command>"`, which
prints one line for a pass and the last 40 lines for a failure.

---

## Contents

- [At a glance](#at-a-glance)
- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Install](#install)
- [Commands](#commands)
- [How a feature run flows](#how-a-feature-run-flows)
- [The ladder](#the-ladder)
- [Budgets: the session and the feature](#budgets-the-session-and-the-feature)
- [The GLM tier: GLM 5.3 Flash through OpenRouter](#the-glm-tier-glm-53-flash-through-openrouter)
- [Branches, checkpoint PRs and the merge](#branches-checkpoint-prs-and-the-merge)
- [Changes outside the repo: an audit log, not a gate](#changes-outside-the-repo-an-audit-log-not-a-gate)
- [The confidence surface](#the-confidence-surface)
- [Intake: ask once, up front](#intake-ask-once-up-front)
- [Secrets from Google Secret Manager](#secrets-from-google-secret-manager)
- [Skill selection](#skill-selection)
- [Hindsight memory, tightly controlled](#hindsight-memory-tightly-controlled)
- [Reviews and memory, once per session](#reviews-and-memory-once-per-session)
- [Token ledger](#token-ledger)
- [Evidence](#evidence)
- [Claude Code vs Claude app](#claude-code-vs-claude-app)
- [Repository layout](#repository-layout)
- [Known limits](#known-limits)
- [Releases](#releases)

---

## What it does

- Takes a feature request ("add rate limiting to /search, 100 req/min per key")
  and implements **just that change and its tests**, atomically: one scoped
  recall, one Task Card, one cheap worker, a scripted check, a PR.
- **Asks first, then finishes.** Before anything is delegated, a Sonnet scout
  works out every routing variable from your code, with evidence and a
  confidence level. You're asked only about the ones that are uncertain *and*
  would change which model does the work, the design choices a worker would
  otherwise guess, and, once per coding session, **how many subagents the
  session may spawn** (Small 1-2, Medium 3-4, Large up to 8). After that the
  run goes to completion without stopping.
- **Pushes the mechanical work down, not the coding.** Sonnet medium runs
  every implementation card, small ones included. Mechanical patches run on
  **GLM 5.3 Flash** and evidence collection on **Inkling**, both through
  OpenRouter (billed to OpenRouter credits, not your Claude plan). An
  OpenRouter key is optional: without one those cards run as Haiku
  subagents on your Claude plan.
- **Never waits for you.** Deploys, index builds, data steps and the merge
  happen when the feature needs them. An audit hook logs each one, labels it
  `review: pending` when it touched production or was on the former
  never-list, and the report and the PR list them for you to look at
  afterwards. There is no live-changes policy, no verdict and no approve
  step; the only command refused is one that would print a secret value.
- **Confidence instead of gates.** Before each Task Card the coordinator runs
  `confidence.py`: one Hindsight recall becomes a sentiment-scored,
  relevance-weighted surface of what the project remembers about these
  files. At or above 0.60 the card proceeds; below it the card is
  **resharded** into smaller cards. Advice about size, never a block.
- **You pick the orchestrator, up front; Opus 5.5 xhigh by default.** The first
  question of a coding session is which model runs the coordinator: Opus 5.5
  at xhigh effort (recommended), GLM 5.3 (the full model, through OpenRouter)
  or Fable 5.2. `--orchestrator glm|fable|opus` answers it in advance; with
  `--auto` and no answer it is Opus 5.5 xhigh. GLM 5.3 coordinates only when
  you ask for it, and Opus 5.5 xhigh runs the coordinator automatically when
  OpenRouter refuses a GLM run (no key, no credits). A hook denies a Fable
  coordinator you did not pick. See
  [The GLM 5.3 orchestrator](#the-glm-53-orchestrator).
- **Fable only when you pick it, or to integrate.** The router never picks
  Fable. Apart from an orchestrator you chose, Fable comes in once, as the
  `integrator`, only when two or more different coding agents wrote code for
  one feature; it resolves the seams itself with its coding tools and returns
  an Evidence Packet. Second opinions and deep verification need an explicit
  switch.
- **Reviews and memory once per session, not per feature.** Codex review,
  adversarial tests and a Fable second opinion run only when you schedule
  them with `/model-router:wrap`, once, over everything the session built.
  Memory is written by a script, through a strict gate, whenever a session
  ends (wrap does it too).
- **Hooks enforce the budget.** A spawn hook denies any subagent past the
  session budget, a second mechanic or design step, the integrator before two
  coding agents have returned, and any review, scribe or other Fable rung
  inside a run. The coordinator is capped at 24 turns.
- **Deterministic everywhere a model is not needed.** Model and effort come
  from a fixed scoring function (`route.py`), skills from a fixed rule engine
  (`select_skills.py`), acceptance from a script that re-runs your checks
  (`verify.py`), the merge from `pr_checkpoint.py`. Golden corpora under
  `tests/fixtures/` pin the behaviour of each of these scripts.

**What it does not do**

- It does not stop to ask. Nothing in a run waits for a verdict: not a
  deploy, not a data step, not the merge. What it did outside the repo is
  the first thing in the report, labelled `review: pending`.
- It does not print secret values. A command whose output would put one in
  the transcript is the one thing the audit hook refuses; workers use
  `with_secrets.py`.
- It does not write undo scripts, backups or rehearsals for live changes.
  Tokens go to the feature; the services' own safeguards are relied on.
- It does not invent a design when the request is ambiguous. It asks at
  intake, or escalates to a design step if you'd rather it chose.
- It does not replace your tests. "Done" means your checks passed, quoted
  verbatim.

---

## Requirements

| Need | Why | Without it |
|---|---|---|
| **Python 3** on PATH (`python3` or `python`) | Every script in the ladder is Python, stdlib only | Nothing runs |
| **Git Bash** on Windows | The hooks are shell scripts (Claude Code already requires it) | Hooks don't fire |
| **An [OpenRouter](https://openrouter.ai) account** with `OPENROUTER_API_KEY` in the environment or in Google Secret Manager, and a few dollars of credit | The GLM tier (mechanic and evidence cards, and a GLM 5.3 coordinator if you pick one) runs through it; it is the only Anthropic-compatible endpoint a Claude Code child process can point at | Those cards run as Haiku subagents on your Claude plan; implementer cards never use it |
| [OpenClaude](https://www.npmjs.com/package/@gitlawb/openclaude) (`npm install -g @gitlawb/openclaude`) | Several OpenRouter agents at once (`openclaude_runner.py fanout` and `team`) | OpenRouter cards run one at a time through `external_worker.py` |
| `gh` CLI, signed in, and a remote | Checkpoint PRs, the final PR, labels and the merge | Same branches made locally, PR bodies saved to `.feature-ladder/checkpoints/`, merged into your base branch locally |
| [Hindsight](https://ui.hindsight.vectorize.io) (Cloud key, or self-hosted) | Project memory and the confidence surface. Cloud runs under about $3 a month and does Hindsight's own extraction and summary inference on its side, so it is worth it for that offload alone; self-hosting works but you pay that inference yourself | Runs proceed with an empty recall and the size prior alone |
| Codex CLI (`npm install -g @openai/codex`, `codex login`) | The once-per-session cross-model review | `wrap --review` says it was skipped |
| `gcloud` signed in | `with_secrets.py` fetches secret values for the one command that needs them | Workers cannot run commands that need a secret |
| The `fable` model on your account | The integrator and the opt-in Fable rungs | Change those agents' `model:` lines |

Confirm the OpenRouter side with `/model-router:workers check --probe`: it
validates the key, shows remaining credit and pings each model.

---

## Install

### Claude Code

```bash
claude plugin marketplace add jakemctigue/feature-ladder
claude plugin install model-router@feature-ladder
```

Or inside a session: `/plugin marketplace add jakemctigue/feature-ladder`,
then `/plugin install model-router@feature-ladder`. The marketplace is still
named `feature-ladder`; the plugin is `model-router`, so the install id is
`model-router@feature-ladder`. An existing install of
`feature-ladder@feature-ladder` is migrated by the marketplace's `renames`
entry. To check the install,
`/agents` should list the fourteen `model-router:*` agents, and `/mcp` should
show `plugin:model-router:hindsight`.

### Claude app

Add the folder `claude-app/model-ladder-router/` (its `SKILL.md` and
`references/app-differences.md`) as a skill on your account. The session needs
code execution and network access to GitHub.

The skill holds no procedure of its own. At the start of a conversation it
downloads this repository at one pinned release tag (currently `v1.24.1`),
unpacks the plugin folder into `.feature-ladder/v1.24.1/`, and then follows
the plugin's own command and coordinator files from that copy, so the app and
Claude Code run the same scripts and the same instructions.
`references/app-differences.md` says how each plugin mechanism is done by hand
in a session that has no hooks and no plugin agents.

**Using it.** Name the skill, then a sub-command, then the request. The
sub-commands are the plugin's commands:

| Say | Same as |
|---|---|
| `model-ladder-router feature <request>` (or just the request) | `/model-router:feature` |
| `model-ladder-router feature:nobs <request>` | `/model-router:feature:nobs` |
| `model-ladder-router brainstorm <request>` | `/model-router:brainstorm` |
| `model-ladder-router brainstorm --from [app-slug] [feature-id]` | `/model-router:brainstorm --from ...` |
| `model-ladder-router research <question>` | `/model-router:research` |
| `model-ladder-router route`, `scope`, `skills`, `workers`, `recall`, `wrap`, `codex-review` | the plugin command of the same name |

The switches `--brainstorm`, `--from-brainstorm` and `--no-bs` on `feature`
still work.

**Getting good results.**

- **Pick the model before you start.** The first feature of a conversation
  asks which model orchestrates: Opus 5.5 at xhigh effort or Fable 5.2. The
  app cannot change the model of a running conversation, so set the model
  picker to the one you intend to answer with. If the two differ, the skill
  says so once and carries on.
- **Answer once.** The skill asks everything it needs in one round: the
  orchestrator, how many subagents the whole conversation may start (Small
  1-2, Medium 3-4, Large up to 8), and only the facts about the request that
  are uncertain and would change the model. Say "just go" to take the
  recommended options. After that it does not stop to ask again.
- **One conversation is one coding session.** The subagent budget, the
  downloaded copy and the end-of-session summary all belong to the
  conversation. Start a new conversation for unrelated work.
- **One feature per request.** A feature is the change and its tests. For a
  whole app, use `brainstorm`: it settles every detail first and queues the
  features, and "build the next feature of the app" continues the queue in a
  later conversation.
- **Work in a folder, ideally a git repository.** Branches and draft pull
  requests are made only when the folder is a git repository and the `gh` CLI
  is signed in; otherwise those steps are skipped and the skill says so.
- **Keys decide what is available.** `OPENROUTER_API_KEY` plus the Claude CLI
  on the machine gives the GLM tier (mechanic cards); without them those cards
  run on Claude subagents and the route says why. `SILK_API_KEY` is needed for
  `feature:nobs`. Memory needs `HINDSIGHT_API_KEY` or a Hindsight connector;
  with neither, the skill says once that memory is off. Keys are read from the
  environment, the repository's `.env`, or `~/.claude/feature-ladder/.env`.
- **If the session cannot start subagents,** the skill still routes: it tells
  you the rung, the model and effort to switch to, and the skills to use.
- **End with `wrap`.** It prints the session summary (every thread, its model
  and cost), writes any queued memory, and runs the Codex review only if you
  ask for it.

### Hindsight (memory)

Use [Hindsight Cloud](https://ui.hindsight.vectorize.io) or self-host. Cloud
is the default recommendation: it costs under about $3 a month and runs
Hindsight's own extraction and summary inference on its side, which is the
part you would otherwise pay for in tokens. Set these in the environment that
launches Claude Code, or as `NAME=value` lines in `~/.claude/feature-ladder/.env`
(or the repository's `.env`): the scripts read all three places, so memory
works even when the variable was set after Claude Code started. The plugin's
MCP server (the fallback path) only sees the launch environment.

| Variable | Default | Meaning |
|---|---|---|
| `HINDSIGHT_MCP_URL` | `https://api.hindsight.vectorize.io/mcp/` | MCP endpoint (`http://localhost:8888/mcp/` when self-hosted) |
| `HINDSIGHT_API_KEY` | *(empty)* | Your `hsk_…` Cloud key, or the server's API key if you enabled auth |
| `HINDSIGHT_BANK_ID` | `feature-ladder` | Fallback bank for folders that aren't git repos (per-repo banks are chosen automatically). Other Hindsight integrations read this variable too and may treat it as "the bank for everything": leave it unset unless you want that |

To self-host with the cheapest-adequate model per operation:
`cd plugins/feature-ladder/hindsight && cp hindsight.env.example hindsight.env`
(the copy is git-ignored), fill in the keys, then `./start-hindsight.sh` and, to check the round trip
(retain, then recall), `pwsh ./test-hindsight.ps1`.

---

## Commands

| Command | What it does |
|---|---|
| `/model-router:feature <request> [--auto] [--no-merge] [--orchestrator glm\|fable\|opus] [--brainstorm] [--from-brainstorm [app-slug] [feature-id]] [--researcher] [--no-bs] [--second-opinion] [--escalate] [--ultra]` | Intake, questions, then one atomic run to a merged PR. With `--brainstorm`: the whole app is settled first, then built feature by feature; `--from-brainstorm` builds a concluded brainstorm's queue (or one feature of it) with no request text and no questions |
| `/model-router:feature:nobs <request>` | The same run as `feature`, with mechanic cards on Silk Compute (implementer cards stay on Claude); replaces typing `--no-bs` |
| `/model-router:brainstorm <request>` | Settle a whole app's details first, then build it feature by feature; replaces `--brainstorm` on `feature`. `/model-router:brainstorm --from <app-slug> [feature-id]` continues a concluded one |
| `/model-router:scope <request>` | Intake alone; the next `feature` with the same text reuses it without asking |
| `/model-router:research <request>` | A short research brief, no build and no questions: what the feature wants from this codebase, a qualitative cost label per agent (never a number) and what to expect |
| `/model-router:wrap [--review] [--adversarial] [--second-opinion]` | End of session: optional reviews over the whole session's diff, then the memory flush |
| `/model-router:route <task or JSON>` | Dry-run the router: which rung, why |
| `/model-router:skills <task> [--list] [--scan]` | Dry-run skill selection; `--list` shows installed skills and broken rules; `--scan` rescans every installed skill into a catalog and reports what the rules miss |
| `/model-router:recall <query>` | One recall for this repo, only the facts about the topic |
| `/model-router:codex-review [--adversarial]` | A Codex review of any branch or uncommitted work, on demand |
| `/model-router:workers [glm \| jev \| claude \| check [--probe]]` | Where the cheap cards run, and a setup check |

Switches on `feature`: `--auto` asks nothing and takes the scout's values and
the recommended options; `--no-merge` leaves the PR stack open;
`--orchestrator glm|fable|opus` picks the coordinator's model for this run
without asking (Opus 5.5 xhigh when nothing is picked); `--brainstorm` settles the whole app before any feature is
scoped (below); `--from-brainstorm` continues its queue; `--second-opinion` allows one Fable answer to one sharp question;
`--escalate` allows the Fable debugging rungs; `--ultra` also allows the
ultra-investigator. Reviews are not feature switches: they belong to `wrap`.
The switches `--brainstorm`, `--from-brainstorm` and `--no-bs` on
`/model-router:feature` still work as aliases of `/model-router:brainstorm`
and `/model-router:feature:nobs`.

**Brainstorm.** `--brainstorm` on `feature` is for a whole app, or a large
piece of one. Before anything is narrowed into features, the scout fills an
app sheet of 30 details, 12 about the application (purpose, users, workflows,
screens, data model, permissions, integrations, notifications, content, edge
cases, what is out of scope, what success looks like) and 18 about the
architecture (platform, stack, frontend, backend, data store, sign-in,
hosting, secrets, background work, files, monitoring, testing, CI, scale,
security, layout, libraries, rollout), plus any the app needs that the sheet
lacks; the sheet is a floor, not a ceiling. Before anything is asked, the
scout runs an `unconventional-thinking` pass over every detail it is not sure
of (name the default, invert the assumption it rests on, look for a real
structural alternative); where one holds up it becomes one more option on that
question, labelled `Unconventional: ...`, asked last and never recommended. `brainstorm.py scan` settles what
the repo's manifests and files already settle, with no model, and the scout
recalls what memory (an earlier brainstorm's architecture included) already
decided. Then you are asked, in batches of four and with no cap: every detail
that is not certain (not only the ones that would change the model) and the
two session questions. Your answers become `.feature-ladder/brainstorm/<slug>.md`
and a feature queue in build order; a feature whose details you changed is
rewritten, and one whose details you all marked not needed is dropped. While
details are still open, or your answers call for ones the sheet lacked (you
picked Stripe: how do refunds work?), the scout proposes them and you get a
follow-up round (`brainstorm.py followup`, `refine`), up to three, all before
anything is built. Then `brainstorm.py remember` stores the settled
architecture in Hindsight, one `` [decision] `arch:<detail>` ... `` fact per
detail you decided or the scout proposed (nothing the repo already shows),
written in the background outside the 12-per-session cap and tagged
`architecture`. Last comes the hand-off question: pass the app to the
implementer now (every feature, or the first only), or not now. "Now" runs
exactly what `--from-brainstorm` runs. Each feature then runs as a normal atomic feature without
asking again, and its cards carry only the details that feature covers. The
session subagent budget still stops the queue; `/model-router:feature
--from-brainstorm [app-slug] [feature-id]` continues it at any time, with no
request text and no questions (the readable sheet prints the exact command),
and builds a plan-only sheet too. Later features of the same app, even plain
ones in another session or on another machine, get the architecture back from
`recall.py`: up to four `arch:` decisions in the feature's area (data, sign-in,
screens, deploys...; the stack, layout and tests always) on their `Memory:`
line, on top of its usual five facts. It adds no agent beyond the Sonnet
scout: no Opus, no Fable.

**Researcher.** `/model-router:research` (or `--researcher` on `feature`) reuses
the intake scan, the scout's proposal, the router and the skill selector, and
writes `.feature-ladder/intake/<slug>-brief.md`: what the feature touches
(files, tests, secret names, outside-repo steps, open decisions), a
"low", "medium" or "high token cost" label per agent with whether it bills to
the Claude plan or OpenRouter credits (no numbers anywhere), and what to
expect. It uses no Opus and no Fable, and at most one Haiku collector call for
an external library the repo does not use. With `--researcher` the run
continues from the same confirmed intake; a later `feature` with the same
request text reuses the brief.

---

## How a feature run flows

0. **Intake.** The scoper scans the repo and reads the code the feature will
   touch, and proposes a value, confidence and evidence for every routing
   variable. `intake.py decide` picks the questions: the session's subagent
   budget (first feature only), uncertain variables whose answer changes the
   model, and open design decisions. You answer once; the confirmed intake
   is binding. The run moves to `feature-ladder/<slug>`.
1. **Recall once.** `recall.py` reuses the scout's recall (one Hindsight
   call, this repo's bank, project tags, capped at 1000 tokens), saves it to
   the run folder and prints the card's `Memory:` line: only the facts that
   name the card's files or words, stale and duplicate ones dropped. No model
   reads the raw recall.
2. **Confidence, then one Task Card.** `confidence.py card` scores the recall
   against the card's files: at or above 0.60 the card proceeds, below it the
   card is resharded into smaller ones (once). `intake.py card` routes each
   card and picks its skills in one call. A hard flag adds one design step
   before the worker; nothing else.
3. **One worker.** Sonnet medium does the change and its tests (a mechanical
   patch goes to GLM 5.3 Flash) and returns an *Evidence Packet* with real
   check output. A GLM card is prepared first: `external_worker.py` fills its `Memory:` line from the
   recall, adds a `Bounds:` line and puts the packet template on the card.
4. **Integrate, only for multi-agent work.** If two or more different coding
   agents wrote code for the feature, the Fable `integrator` reads the packets
   and the combined diff (`git add -N . && git diff <base>`, so uncommitted
   and untracked work and every earlier checkpoint are in it), resolves the
   seams itself with its coding tools, and returns an Evidence Packet -
   `coherent` (diffs already fit) or `integrated` (it fixed seams). One
   worker's work skips this step.
5. **Verify with no model.** `verify.py` re-runs the checks and flags files
   outside the card's scope. A failure is re-dispatched once, then one band
   up once, then reported `partial`.
6. **Accept and merge.** The coordinator queues the packet's memory
   candidates (through the memory gate), writes `FEATURE-REPORT.md` with the
   confidence lines, the `review: pending` list and the token table, and
   `pr_checkpoint.py finish` opens the PR, labels the stack and merges every
   entry into your base branch.

The coordinator can also write the plan to a file and run `run_cards.py run
--plan <file>` once: the script runs each card's worker, then `verify.py`,
re-dispatches a failed card once, and prints one JSON summary (exit 0 when
every card is accepted, 1 when a card failed, 2 for a bad plan, 4 when the
session budget is spent), so the coordinator model does not wait on each
worker. `intake.py go "<request>" --fields '<json>'` chains scan, recall,
decide, apply and card in one call and returns either the card (`fast:
true`) or the questions to ask.

Throughout, nothing stops for you. Non-critical choices are decided and
listed under Assumptions. A **critical decision** is decided with the
recommended option and parked in a draft PR that explains how to switch.

---

## The ladder

| Level | Agent | Model / effort | Daily job |
|---|---|---|---|
| I | `scoper` | Sonnet 5.5 / medium | Intake: settles every routing variable with evidence before anything is delegated |
| T0 | `mechanic` | GLM 5.3 Flash, else Haiku / low | Mechanical patches, docs drafts, fixtures; at most one per feature |
| T1 | `evidence-collector` | Inkling (OpenRouter), else Haiku / medium | Collect current sources, extract claims, prepare evidence; read only |
| T2 | `implementer` | **Sonnet 5.5 / medium**, every score 4–14 | Bounded coding and its tests: the default rung |
| T3 | `implementer` | Sonnet 5.5 / high | Bounded coding, harder |
| T4–T5 | `senior-implementer` | Opus 5.5 / medium–high | Difficult implementation under an agreed design |
| D | `domain-expert`, `domain-expert-high` | Opus 5.5 / medium–high | One design step, only on a hard flag |
| **C** | **`coordinator`** | **Opus 5.5 / xhigh (default); GLM 5.3 through OpenRouter or Fable 5.2 only when you picked it up front** | **Confidence, card, dispatch, verify.py, accept, merge: 12-24 turns** |
| **FI** | **`integrator`** | **Fable 5.2 / medium** | **Once per feature, only after two or more different coding agents wrote code; coding tools to reconcile seams, runs the checks, returns an Evidence Packet** |
| F-Low | `second-opinion` | Fable 5.2 / low | Only with `--second-opinion` |
| F-High | `deep-verifier` | Fable 5.2 / high | Only with `--escalate` |
| F-Extra | `architect-escalation` | Fable 5.2 / xhigh | Only with `--escalate` |
| F-Ultra | `ultra-investigator` | Fable 5.2 / max | Only with `--ultra` |
| X | `codex-reviewer` | Haiku / low driving **OpenAI Codex** | Only at `/model-router:wrap --review`, once per session |

### Deterministic model routing

`skills/complexity-router/scripts/route.py` is a pure function: task facts
in, rung out. Points come from files, lines changed, modules touched, new
dependencies, public API changes, persistence, security, concurrency,
cross-system work, missing tests, ambiguity, novelty and blast radius. Score
bands: mechanic (0–3, the only band on the GLM tier), implementer medium
(4–14, all on Sonnet medium), Sonnet high (15–19), Opus medium (20–23), Opus high (24+, design required). The
router never returns Fable. A hard flag (approach genuinely open, whole-app
blast radius) adds one design step and never changes the size. A short
request is not an ambiguous one: ambiguity is judged from the code. Run
`route.py --table` for the full table. `tests/fixtures/routing/golden_cases.json`
pins 23 routes and budgets; change the router and the golden tells you.

---

## Budgets: the session and the feature

Cost scales with agents × turns × context, because every turn of every agent
re-reads its whole context. Two budgets cap it, both enforced by hooks:

**Orchestrator** (asked once per coding session, first): Opus 5.5 xhigh
(recommended and the default), GLM 5.3 through OpenRouter or Fable 5.2 runs
the coordinator (Opus 5.5 xhigh also takes over when OpenRouter cannot run a
GLM coordinator you asked for).
`session_budget.py orchestrator` shows it; `--set glm|fable|opus` changes it
mid-session.

**Session** (asked once per coding session): Small = 2 subagents, Medium = 4,
Large = 8. The intake scout and the coordinator aren't counted; every
worker, expert, reviewer and GLM worker is. A new Claude Code session asks
again; `session_budget.py set --size L` raises it mid-session.

**Feature** (from the score):

| Size | Score | Workers | Worker turns | Coordinator turns |
|---|---|---|---|---|
| S | 0–9 | 1 | 30 | 12 |
| M | 10–19 | 1, or 2 for two independent file sets | 30 | 20 |
| L | 20+ | up to 4 | 40 | 24 |

Worker turn caps follow the feature's size: `max_turns` in the card's route
and `--max-turns` on the runner command; the coordinator's cap is
`budget.coordinator_turns` (hard cap at every size). A worker stopped at its
cap returns `partial`.

Every size: at most one mechanic, a design step only on a hard flag, no Codex,
no scribe, no check-runner, and no Fable rung but the integrator (once, after
two coding agents; it is not counted as a worker).

---

## The GLM tier: GLM 5.3 Flash through OpenRouter

Worker turns are where the tokens go, and on Claude they all count against
the plan. Cards whose route says `provider: glm` (every mechanic card; no
implementer card, small ones included, which run on Sonnet medium) run as a child
`claude -p` whose environment points at OpenRouter
(`ANTHROPIC_BASE_URL=https://openrouter.ai/api`, the key from Google Secret
Manager or `OPENROUTER_API_KEY`, the model pinned through
`ANTHROPIC_DEFAULT_*_MODEL`). Same tools, same Evidence Packet, same guard
hook; billed to OpenRouter credits at GLM prices (about $0.15/M in, $0.50/M
out). It is on by default whenever the Claude CLI and a key are present;
without them the card runs on the routed Claude rung and says why.

**Why OpenRouter.** The ladder's cost model assumes the two cheapest kinds of
card are cheap: every mechanic card and every evidence card is meant to cost
cents, not Claude plan tokens. Only OpenRouter gives a Claude Code child
process a GLM (or `jev-router`) endpoint with the Anthropic-compatible API
that `claude -p` speaks, so it is the one external account the plugin uses.
Set `OPENROUTER_API_KEY` in the environment or in Google Secret Manager,
keep a few dollars of credit on it, and confirm with
`/model-router:workers check --probe`. The fallback to Claude exists so a
run never fails for lack of a key: those cards then run as Haiku subagents on
your plan. Implementer cards run on Sonnet medium either way.

**Other providers.** In the Claude app, which only needs a chat endpoint for
the cheap rungs, a [Together.ai](https://www.together.ai) or
[OpenHands](https://www.all-hands.dev) key would probably serve in
OpenRouter's place. Neither has the Claude Code and Codex CLI integrations
that the Claude Code harness relies on (the child `claude -p` process, the
Codex review at wrap), so they are untested here and not a substitute for
the plugin.

**What the runner hands the cheap model.** `external_worker.py run`
prepares the card before the child gets it, because a small model follows
what is on the card and little else. It fills a `Memory:` line from the
feature's saved recall (only the facts that bear on the card, the same ones
`confidence.py` scores, at most five; never unrelated filler), adds a `Bounds:` line (max turns, timeout, edit only the
`Scope:`, how much session budget is left) and puts the Evidence Packet
template on the card itself instead of only in the system prompt. A
coordinator's own `Memory:` line is kept as written. The prepared card and
what was added are stored in `.feature-ladder/evidence/<id>-external.json`.
The child session starts with `--strict-mcp-config`, the card's own MCP
config and `--disable-slash-commands`, so it loads none of the user's MCP
servers and no skill listing. `openrouter.setting_sources` in
`providers.json` optionally narrows the settings sources (off by default,
because the user's settings enable this plugin's hooks). The plugin's own
agents carry a `tools:` allowlist with no MCP tools.

| Setting | Cheap cards run on |
|---|---|
| `/model-router:workers glm` (default) | the budget level's models (below) |
| `/model-router:workers jev` | `typesafe/jev-router` (picks a model and effort per request; variable price) |
| `/model-router:workers claude` | Haiku subagents (mechanic and evidence cards) |

T1 evidence cards (`provider: inkling`) run on Thinking Machines' Inkling
family with read-only tools: no edits, web pages through WebFetch where the
session offers it, else `curl` through Bash. Without OpenRouter they run on
Haiku medium. Everything else stays on Claude: every implementer card
(Sonnet medium by default, up to Opus), the design step and Fable. External workers count against the session budget like any other.

**Budget level: the best model each rung can afford.** `"budget"` in
`~/.claude/feature-ladder/providers.json` (or `FEATURE_LADDER_BUDGET` for one
command) is `low`, `standard` (the default) or `high`. The table is fixed in
`model_catalog.py`, so the same card always gets the same model:

| Level | Mechanic (T0) | Implementer (explicit runs only) | `implementer-high` (explicit runs only) | Evidence collector (T1) |
|---|---|---|---|---|
| `low` | Inkling 2 Mini | GLM 5.3 Flash | GLM 5.3 | Inkling 2 Mini |
| `standard` | GLM 5.3 Flash | GLM 5.3 Flash | GLM 5.3 | Inkling 2 Small |
| `high` | GLM 5.3 Flash | GLM 5.3 | Kimi K3.1 Pro | Inkling |

The router sends no implementer card to OpenRouter, so the two implementer
columns apply only to a card you run there on purpose
(`external_worker.py run --rung implementer`). A GLM orchestrator, when you ask
for one, is GLM 5.3 at every level. A model you name under
`"openrouter": {"models": {"<rung>": "<id>"}}` wins for that rung, and so does
`FEATURE_LADDER_WORKER_MODEL`. Each model has a next-best one: a card whose
model OpenRouter no longer serves, or that is busy before doing any work,
moves to it once (Kimi K3.1 Pro to GLM 5.3 to GLM 5.3 Flash; Inkling to
Inkling 2 Small to Inkling 2 Mini), then to its Claude rung.
`python3 skills/orchestration-ladder/scripts/model_catalog.py check` compares
the active level with OpenRouter's live catalogue (listed, tool use, price).

The table comes from the benchmark (`scripts/bench/ladder_bench.py run
--compare`, 2026-11-26, two runs per task and model): every candidate passed
every card of its rung, so on bounded cards the cheapest passing model is the
best one a level can buy, and a higher level buys headroom for harder cards.
Cost per card at list price: mechanic Inkling 2 Mini $0.004, GLM 5.3 Flash
$0.007, GLM 5.3 $0.010; implementer GLM 5.3 Flash $0.008, GLM 5.3 $0.011,
Inkling 2 Small $0.015, Kimi K3.1 Pro $0.040; evidence collector Inkling 2
Mini $0.003, Inkling 2 Small $0.010, Inkling $0.047. The cards are small and
bounded, which is what these rungs get; they do not show which model copes
best with a hard card, so run the benchmark again before changing a row.

**Every card conforms to the Hindsight recall.** Whatever starts a card (the
OpenRouter worker, a Claude rung the GLM orchestrator dispatches with
`external_coordinator.py dispatch`, an OpenClaude fanout, the lead of an
OpenClaude team), a card with no `Memory:` line gets one from the feature's
saved recall, filtered to that card's files. When there is no saved recall
(a card started by hand, a fanout or team outside a coordinator's loop), the
runner recalls once through `recall.py` first, and a card that still has no
memory says why (`Memory: none (Hindsight is off: ...)`). A team lead is
handed the filtered facts and copies them onto the cards it writes.
`FEATURE_LADDER_RECALL=off` skips that recall for one command.

### The GLM 5.3 orchestrator

The coordinator was most of a small feature's cost: in the v1.21.0 benchmark
an Opus xhigh coordinator used about 507k tokens against about 93k for the
worker that wrote the code. Planning the feature and writing the task cards
is higher-level work, so by default it runs on Opus 5.5 at xhigh effort, a
Claude subagent on your plan. GLM 5.3 (`z-ai/glm-5.3`, the full model, not
Flash) runs it only when you ask for it: pick GLM 5.3 in the orchestrator
question, or pass `--orchestrator glm`.

A Claude Code subagent can only run on a Claude model, so the GLM coordinator
runs the way the GLM workers do: `external_coordinator.py run` starts a child
`claude -p` session pointed at OpenRouter, with the coordinator's own
instructions, the same hooks (audit, ledger) and the same scripts. The main
session starts it in the background and relays its report, exactly as it
relays a coordinator subagent's.

That child has **no Agent tool**: a subagent started from an OpenRouter
session would bill OpenRouter at API prices. For a card the router sends to a
Claude rung (Sonnet medium and up, a design step, the integrator) it runs
`external_coordinator.py dispatch`, which starts that agent in a grandchild
`claude -p` on your own Claude sign-in, with the agent's instructions, model
and effort, after the same session budget and spawn rules the hook applies to
an Agent call. GLM and Inkling cards run through `external_worker.py` as
before. So the bill splits three ways: the coordinator and the cheap cards on
OpenRouter credits, the Claude rungs on your Claude plan.

| If | Then |
|---|---|
| no `claude` CLI or no OpenRouter key | the question still lists GLM 5.3, says it is unavailable here and that Opus 5.5 xhigh runs instead |
| OpenRouter refuses the key or has no credits (nothing ran) | `run` exits 3; the main session tells you and dispatches the Opus xhigh coordinator |
| the GLM coordinator fails or times out after doing work | `run` exits 1 with what it printed; the run may need `pr_checkpoint.py finish` or `abort` |
| a Claude rung cannot start (not signed in) | `dispatch` exits 3 and gives the budget slot back; the card closes `partial` |

`{"orchestrator": {"model": "<id>", "max_turns": 40, "timeout": 5400}}` in
`providers.json` changes the model or the limits; `external_coordinator.py
check --probe` checks the key and the model. `--no-bs` never moves the
coordinator: Silk is for mechanic cards only. The Claude app cannot do this
(the conversation itself is the orchestrator there), so its question still
offers Opus 5.5 xhigh or Fable 5.2.

### Many agents on OpenRouter: OpenClaude

Claude can start as many OpenRouter agents as a job needs, at the same time,
through [OpenClaude](https://www.npmjs.com/package/@gitlawb/openclaude)
(`npm install -g @gitlawb/openclaude`, the `oc` command): a Claude Code fork
that talks to any OpenAI-compatible endpoint. OpenClaude has what a `claude -p`
child pointed at OpenRouter lacks, a working Agent tool whose agents each run
on their own OpenRouter model. Nothing needs setting up in OpenClaude: the
endpoint, key, models, agents and hooks are passed on its command line and in
its environment, and the Claude Code session it was started from is stripped
out of that environment.

| Command | What runs |
|---|---|
| `openclaude_runner.py fanout --card A --id T1 --rung implementer --card B --id T2 --rung mechanic` | One OpenClaude agent per card, all at once (`--parallel`, default 4), each on its rung's OpenRouter model or `--model`; packets in the order given, one evidence file and ledger row per card |
| `openclaude_runner.py team --prompt-file F --agents N` | One OpenClaude lead on GLM 5.3 whose Agent tool starts up to N agents (at most 8): mechanic and implementer on the GLM tier, the evidence collector on Inkling, anything else on the lead's model |
| `openclaude_runner.py check --probe` | OpenClaude found, its version, the key, a ping to each model |

The coordinator uses `fanout` whenever two or more cards go to OpenRouter and
their Scopes do not overlap. Every agent still takes a session budget slot
under the same rules as a subagent: `fanout` charges each card before
anything starts, and `team` puts a PreToolUse hook on the lead's Agent tool
that holds it to N and to the session budget. Cost is not the limit: it all
bills OpenRouter credits, never the Claude plan. Without OpenClaude or a key
both exit 3 and the cards run one by one on their own runners. A `--no-bs`
run keeps its cards on `external_worker.py`, because Silk is reached through
its Anthropic-compatible endpoint.

### `--no-bs`: Silk Compute, per run

`/model-router:feature <request> --no-bs` moves the mechanic cards, for that run
only, to [Silk Compute](https://silkcompute.com/docs/claude-code): an
Anthropic-compatible endpoint serving abliterated open-weight models, billed to
your Silk balance. Nothing saved turns it on; without the switch every card
routes exactly as above. Silk is capped at the same tier as OpenRouter: it takes
mechanic cards and nothing else.

| Card | Router score | Model | If it is busy |
|---|---|---|---|
| mechanic (T0) | 0-3 | DeepSeek V4.1 Flash 1017 Fast | GLM-5.3 Flash |
| every implementer card (T2 and up) | 4+ | stays on Claude | |
| evidence collector (T1) | read-only research | stays on Haiku (Silk has no T1 model) | |

The fallback runs only when the first model turned the card away before doing
any work (Silk's 429 `rate_limited`, 503 `under_capacity`, or a 429
`concurrent_request_limit` still there after waiting 5, 10 and 15 s: that limit
covers the whole account, so the same model is retried first); when both are
busy the card runs on its Claude rung. The key is `SILK_API_KEY` from the
environment, the repo's `.env` (git-ignored), `~/.claude/feature-ladder/.env`, or
Google Secret Manager, in that order; `/model-router:workers check --no-bs --probe` shows
the balance and probes every model. Cost per card is the approximate drop in Silk's
`/v1/balance` (cards running together share one balance; a top-up mid-run makes
it unknown). A `"silk"` block in `providers.json` can change the mechanic
model, and `--model` still names a model on purpose for one run.

The child process is Claude Code itself, so OpenRouter's documented Claude
Code integration applies ([their cookbook](https://openrouter.ai/docs/cookbook/coding-agents/claude-code-integration.md)).
Their API is a single stable `v1` with changes announced in the changelog,
so nothing is pinned ([versioning](https://openrouter.ai/docs/api_reference/versioning)).

---

## Branches, checkpoint PRs and the merge

`skills/orchestration-ladder/scripts/pr_checkpoint.py` handles the branches.

| Step | What it does |
|---|---|
| `start` | Creates `feature-ladder/<slug>` from your branch (uncommitted changes committed first or stashed, as you chose), records the budget and switches, and turns on the audit hook for this repo |
| `checkpoint` | Commits, pushes and opens a **draft PR** saying what was assumed and how to switch, then continues on `feature-ladder/<slug>-pt2` stacked on it |
| `finish` | Opens the final PR on top of the stack, labels every PR `review: pending`, merges the stack and prints each result; `--no-merge` leaves it open |
| `abort` | Turns the hook off after a run died midway; branches and commits stay |

**Every entry lands on your base branch.** A stacked checkpoint PR is opened
against the previous feature branch so that its diff is readable, but
`finish` merges each entry, in order, into the *original* base recorded at
`start`: a stacked PR is retargeted with `gh pr edit --base` first, then
marked ready and merged. With `main <- feature/a <- feature/b`, `main` ends
up with both. If GitHub can only queue an entry (auto-merge when checks
pass), the later entries are still retargeted and merged and the queued one
is listed as pending. If GitHub refuses an entry outright (branch
protection, a conflict), `finish` reports which and stops there; nothing is
forced. A test builds a real two-checkpoint stack and asserts the base
contains the final entry's changes.

Without a remote or the `gh` CLI, the same branches are made locally, each
PR description is saved in `.feature-ladder/checkpoints/`, and `finish`
merges each entry into your base branch locally with `--no-ff`.

---

## Changes outside the repo: an audit log, not a gate

Code on a branch is always reversible, so `irreversible` only means effects
outside the repo (in routing it is a +3 risk weight, not a stop). Those steps
are run when the feature needs them, never parked.
`skills/orchestration-ladder/scripts/irreversible.py` classifies every shell
command during a run, with no model tokens, and the `PreToolUse` hook records
the result in `run.json`:

| Tier | Examples | What happens |
|---|---|---|
| **mundane** | emulator, dev or staging targets; `firebase deploy`; index builds; exports; dry runs; anything that doesn't destroy production data | runs, logged |
| **risky** | `firestore:delete`, `firestore import`, destructive SQL, migration/backfill scripts against production | runs, logged `review: pending` |
| **never** | the former never-list: merging PRs; pushing or force-pushing your base branch; deleting a project, database, repo or backups; weakening database protection; `rm -rf` of `/` or your home folder | runs, logged `review: pending`, named first in the report and the PR |
| **secret** | `gcloud secrets versions access`, `cat .env`, `printenv`, `echo $X_KEY` | **refused** - the one denial; use `with_secrets.py` |

Production is recognised from `.firebaserc` aliases, `--project` flags and
words like `prod`/`staging` in the command; an unknown target on a real cloud
tool is treated as production. Only the executable part of a command is
classified (quoted strings, heredocs and comments are stripped), so a commit
message or a `grep` that mentions `DROP TABLE` is not a command. Code a shell
still runs is classified too: `bash -c '...'`, `eval`, a heredoc fed to a
shell, `$(...)`, backticks, and the command after `--` in `with_secrets.py`.
Every action is listed in a table in `FEATURE-REPORT.md` with its review
status; `irreversible.py pending` prints the `review: pending` rows as a
checklist and `finish` puts the same list in the PR body.

---

## The confidence surface

What the gates used to decide is decided from the project's own memory.
`skills/orchestration-ladder/scripts/confidence.py` takes the feature's
Hindsight recall and the card (or the command) and returns one number:

- **An emotionally textured surface.** Every remembered fact is scored for
  sentiment with a lexicon (no tokens) or, with `--scorer jev`, by Jev
  through OpenRouter: a `[pitfall]` reads as a warning, a `[convention]` or
  `[test-strategy]` as steady ground, and the words in the fact ("timed out",
  "passes green") move it further. Each fact is weighted by how closely it
  touches the card's files and commands. The result has a mood: `unknown`,
  `wary`, `steady` or `confident`, and a one-line texture that quotes the
  facts that weighed most.
- **One number.** A prior from the card's size (S 0.75, M 0.65, L 0.55) or
  the command's tier (mundane 0.72, risky 0.55, never 0.50), plus a quarter of
  the surface's sentiment, minus a little for each relevant pitfall, plus or
  minus the checks that have passed or failed so far. Clamped to [0.05, 0.98].
- **Two outcomes, no block.** At or above `0.60`
  (`FEATURE_LADDER_CONFIDENCE_THRESHOLD`) the card proceeds. Below it the
  card is **resharded**: split into the number of smaller cards it names, by
  independent file sets, one concern each, with a fresh score per shard
  (once per feature, then proceed and record the number). For a command,
  "reshard" means run its preview or dry-run form first when the tool has
  one, then the real one. Everything is written next to the action in
  `FEATURE-REPORT.md`.
- **Counts only relevant memories.** A memory moves the sentiment only when it
  names one of the card's files or two distinctive words of its title; a
  pitfall about another part of the repository no longer makes a card look
  risky.
- **Reads the recall as the MCP server returns it.** `recall.py` saves the
  recall result verbatim. `confidence.py` decodes MCP envelopes at
  any depth (a `result` JSON string, or JSON inside `content[].text`), so
  each memory is scored on its own with its tag intact rather than the whole
  response counting as one note. `tests/fixtures/mcp_recall_envelopes.json`
  holds both shapes.

`confidence.py card --action "<title>" --paths <files> --size S --memories recall.json`
is the call; `--live --query "<text>"` lets it recall on its own through the
same gate. `confidence.py score "<text>"` shows the lexicon's view of a line.

---

## Intake: ask once, up front

`skills/complexity-router/scripts/intake.py` has three steps:

- `scan` reads the repo without changing it: candidate files, test files and
  the test command, the areas present (database, auth, API, workers, outside
  clients) and git state. It gives each variable a first guess.
- The `scoper` agent reads the code and corrects every value with evidence and
  a confidence level.
- `decide` asks about a variable only when its confidence is not high **and**
  flipping it changes the rung. It also checks whether several small guesses
  together would change the rung. Open design decisions are always asked.
  Uncommitted changes in your checkout get one question: include them as their
  own commit, stash them, or stop. There is no live-changes question: what
  the feature needs outside the repo runs and is logged for review.
- Two session questions come first, once per coding session: which model
  orchestrates (Opus 5.5 xhigh, GLM 5.3 or Fable 5.2) and how many subagents
  the session may spawn.

`--auto` asks nothing and takes the scout's values and recommended options
(the orchestrator is then Opus 5.5 xhigh unless `--orchestrator` says otherwise).
`/model-router:scope` runs intake alone and saves it; the next
`/model-router:feature` with the same request text reuses it without asking.

---

## Secrets from Google Secret Manager

API keys for the services your code talks to (Firestore, Stripe, Discord,
OpenAI, anything) stay in Secret Manager. The scout reads the code and lists
the secret **names** the feature needs (`defineSecret("X")`,
`projects/p/secrets/X`, `process.env.X_KEY`, `.env.example` keys); the
coordinator puts them on each Task Card. A worker that must run something
needing a key runs it as

```
with_secrets.py --secret NAME[=ENV_VAR] -- <command>
```

which fetches the value with your own `gcloud` sign-in, puts it in that one
command's environment and masks it in the output. The audit hook denies
anything that would print a value into the transcript; that is its only
denial. Deleting, disabling, re-sharing or creating a secret runs and is
logged `review: pending`. Values never reach a report, PR, commit, memory or
Codex prompt. The hook classifies the command after `--` exactly as if it
ran on its own, so a production step inside the wrapper is logged like any
other.

---

## Skill selection

A subagent normally starts with the description of every installed skill and
can load any of them. With hundreds of skills installed, that wastes tokens
and invites the wrong skill. feature-ladder makes skill choice explicit,
repeatable and auditable.

1. After routing, the coordinator runs
   `skills/skill-selector/scripts/select_skills.py` with the task's `role`
   (from the router), `kind`, `paths` (the card's scope), `text` (goal and
   description) and router `flags`.
2. The script scans the skills installed on that machine (personal skills,
   project `.claude/skills`, installed plugins, and in the Claude app the
   synced account and plugin skills) and applies the rules in
   `skill-rules.json`.
3. It returns at most `max_skills` skills (default 3) within a character
   budget of skill text: `max_chars_by_role` per router role (shipped
   defaults: mechanic 0, implementer and evidence collector 6,000, senior
   implementer and domain experts 30,000), else `max_chars` (default 20,000).
   The top skill is always given: when it is larger than the budget it is cut
   at a heading boundary, with a line naming the full file, instead of being
   dropped. Anything cut is
   reported, never silently included.
4. `--inject --out .feature-ladder/cards/<task>-skills.md` writes those
   skills' text to a file only the worker reads, and prints the exact skill
   names and files it used. The decision never changes between runs for the
   same input; `tests/fixtures/skill_ranking/cases.json` pins 18 rankings.
   One SKILL.md is never injected twice under two names.

### Rescan

`select_skills.py --scan` (or `/model-router:skills --scan`) walks every
installed skill and writes `~/.claude/feature-ladder/skill-catalog.json`: one
record per SKILL.md with its names (a plugin's skills answer to both the
marketplace key and the manifest name, `data-agent-kit:` and `dak:`), source,
size, content hash and description, including multi-line YAML descriptions.
It reports the rules whose skill is not installed, the installed skills no
rule reaches, and what was added, removed or edited since the last scan. The
same installed skills always produce the same catalog and digest; `--check`
writes nothing and exits 1 on a rule pointing at a missing skill or on drift.
No model is involved.

### Rules

Rules are merged in this order; a later file replaces a rule with the same
`id`, and `"disable": ["id"]` removes one:

1. `plugins/feature-ladder/skills/skill-selector/skill-rules.json`, the shipped defaults
2. `~/.claude/feature-ladder/skill-rules.json`, your personal rules (survive plugin updates)
3. `<repo>/.feature-ladder/skill-rules.json`, per-project rules

The shipped defaults were refreshed against a rescan in v1.16.0. They cover
debugging, TDD, planning, code review, library docs (Context7),
BigQuery/dbt/Dataform/Dataflow/Spark and pipeline orchestration, Python
dependencies, notebooks, ML practice, data-loss prevention, security
hardening (the router's `security` flag), API design (`public_api`),
performance, observability, deprecation, refactoring, CI/CD, ADRs, browser
testing, Chrome extensions, Valibot, pre-commit hooks, schema markup,
analytics tracking, charts, OpenRouter, Checkly, Railway, Cerebras, front-end
UI, MCP servers and Office files. The AWS, Figma and ComfyUI rules were
removed: none of those skills is installed any more. Rules that name skills
you don't have are simply skipped; `--list` and `--scan` show which ones
those are.

`mcp_rules` in `skill-rules.json` pick a card's MCP servers by the same
conditions as the skill rules (the shipped rules select `context7` for a new
dependency or library keywords, and `playwright` for UI files), at most
`max_mcp` (2) and none by default. `intake.py card` writes them to
`.feature-ladder/cards/<id>-mcp.json`.

```
/model-router:skills Fix the crash when the S3 upload times out     # dry run
/model-router:skills --list                                          # what it sees, broken rules
/model-router:skills --scan                                          # rescan into the catalog, coverage report
python3 select_skills.py '{"role":"implementer","kind":"code","paths":["src/Form.tsx"],"text":"Fix crash on empty submit"}'
```

---

## Hindsight memory, tightly controlled

Memory is on in every mode (feature runs, `--brainstorm`, `--researcher`,
`--no-bs`, `/model-router:research`, `/model-router:recall`, GLM and Silk
cards, the Claude app), with no model in the loop:

- **The right bank:** one bank per repository, found deterministically (a
  pinned id in `.feature-ladder/hindsight.json`, else
  `coding-agent::<owner>-<repo>`, `<owner>-<repo>`, `coding-agent::<project>`,
  `<project>`). A bank is created only by the first memory write; a cached
  "no bank yet" is re-checked at session start, so a bank another clone
  created is found.
- **The key, wherever it is:** `HINDSIGHT_API_KEY` is read from the
  environment, `<repo>/.env`, `~/.claude/feature-ladder/.env` or (Windows) the
  saved user variables. Without one, the session-start line says memory is
  OFF and why, instead of failing quietly.
- **One read, only relevant facts:** `recall.py` makes the feature's one
  recall (the scout's, reused by the coordinator) with tags
  `project:<repo>` and `project:<folder>` and `tags_match: any_strict`, so
  clones in differently named folders share memory and untagged memories
  never come back; at most 1000 tokens, no `observation` copies, at most 3
  recalls per feature. It then keeps only the facts that name the work's
  files or two distinctive words of the request, drops duplicates and
  memories whose named paths no longer exist, ranks by relevance and
  recency, and prints at most five as the card's `Memory:` line. The same
  rule decides what `confidence.py` counts and what a GLM card is given.
  When the script cannot reach Hindsight it prints the exact arguments for
  one MCP `recall` instead. `reflect`, knowledge pages and bank edits are
  denied on the plugin's server; a Hindsight server of your own is left
  alone outside a run.
- **No writes during a run.** Workers list facts as `[kind] fact` under
  `Memory candidates:`; the coordinator queues the ones a future task could
  act on, and the gate checks each line on the spot.
- **Only useful facts:** a memory must be one fact of 25–280 characters, of
  kind `decision`, `convention`, `pitfall`, `interface` or `test-strategy`,
  name a path, identifier, command or flag in the repo, contain no narration
  or summary, and not duplicate anything already stored. There is no
  `outcome` kind: what a feature did is in git.
- **Written verbatim, whenever a session ends:** the SessionEnd and
  SessionStart hooks run `memory_gate.py flush` detached (never during a run,
  never from a GLM child, not again for 10 minutes after a failure), and
  `/model-router:wrap` runs it in the foreground. It writes the queue
  straight to the bank over MCP. No scribe agent, no rewording: new banks
  are set to Hindsight's `verbatim` extraction mode (for a bank made by an
  earlier version, run `resolve_bank.py --configure` once). At most 12
  memories per flush; lines over the cap stay queued. A fact is marked as
  written only after the write happened, so a failed write can be retried.

---

## Reviews and memory, once per session

A different model family catches different mistakes, but paying for it on
every small feature is what burned the budget. `/model-router:wrap` is the
end-of-session step: it flushes the memory queue, prints the session summary
(the cost of every thread, the OpenRouter balance, the Hindsight status) and
the ledger, and closes the session budget. Reviews run only there, once, over the whole session's
diff, and only when asked:

- **`--review`:** Codex, read-only sandbox, through the official Codex CLI and
  your own Codex sign-in. Structured findings (severity, file, line, why,
  fix, repro); the script drops `low` findings and duplicates with no model
  tokens, and a `git status` check flags anything touched outside the review
  folder (a background indexer writing its own database, for instance, is
  reported but is not Codex's doing).
- **`--adversarial`:** Codex writes attack tests only under
  `.feature-ladder/adversarial/<slug>/` and runs them.
- **`--second-opinion`:** one Fable answer to the single most consequential
  open point.
- **Report, don't loop:** findings are listed with their repro commands and a
  verification card; each confirmed bug becomes its own
  `/model-router:feature` request. No fix rounds, no re-review.

Records are saved to `.feature-ladder/reviews/`. On demand, for any branch or
uncommitted work: `/model-router:codex-review [--adversarial]`.

---

## Token ledger

Every run records what each rung cost, with no model tokens spent. When a
subagent stops, the `SubagentStop` hook (`hooks/scripts/ledger.py`) reads its
transcript, sums input, cache-read, cache-write and output tokens, parses the
rung, model, effort and task id from its Task Card, and appends one line to
`.feature-ladder/runs/<slug>/usage.jsonl`. `ledger.py report` prints a table
by rung and model. The coordinator pastes it into `FEATURE-REPORT.md` at
acceptance, and `/model-router:feature` prints the complete table after the
coordinator has finished, so the coordinator's own cost is included. The
ledger is what the router bands, skill budgets and rung choices get tuned
against; without it those are guesses.

### Session summary: the cost of every thread, and what is left

`session_summary.py` (no model) prints one row per thread: this conversation,
each orchestrator, every worker card, design and integration step, with its
model, where it was billed and what it cost. `/model-router:feature` prints
it for the run it just finished (`--slug`), and `/model-router:wrap` prints
it for the whole session before closing it.

- **OpenRouter threads** show the thread's tokens at the model's listed
  price, marked `est.`. OpenRouter's usage counter trails a request by up to
  a minute, so the difference around one thread can be zero or hold the
  thread before it; that difference (marked `key`) is used only for a thread
  that reported no tokens, such as an OpenClaude agent, and an OpenClaude
  fanout's one charge is split between its cards. Under the table is what
  the key was really charged since the session's first OpenRouter thread:
  that total is exact.
- **Claude plan threads** are not charged per token; the figure in brackets
  is what the same tokens would cost at Anthropic's list prices.
- **OpenRouter balance**: credits left on the account (bought minus used)
  and what is left of this key's own limit.
- **Hindsight**: Hindsight Cloud has no balance endpoint, so the summary
  shows what its API does tell (the key works, this repository's bank, how
  many memories it holds, how many this session wrote) and says that the
  prepaid credit balance is on Hindsight Cloud's Billing page.
- **`Ctx/turn`**, **`Write %`** and **`Budget`** per thread: cache-read
  tokens per turn, the cache-write share, and the turns used against the
  size's turn budget.
- **Weighted tokens**: one line per feature, weighting input ×1, cache read
  ×0.1, cache write ×1.25 and output ×5.
- **First-pass acceptance** per score band, read from
  `.feature-ladder/evidence/history.jsonl`, which
  `verify.py run --score N --size S|M|L` appends to.

### Benchmark

`python3 plugins/feature-ladder/scripts/bench/ladder_bench.py run` runs five
fixed Task Cards (two mechanic, two implementer, one read-only evidence card)
through the real worker path, each in a fresh temporary repository, and
grades each with its own check command, never with a model. Without options
it uses the active budget level's models; `--compare` runs each rung's
candidate models side by side. It prints pass or fail, turns, time, tokens
and cost per run, and a summary per model. It spends OpenRouter credits
(about a cent a card) and no Claude plan tokens.

---

## Evidence

Everything that can be checked without a model is checked in and pinned:

| Evidence | Where | Catches |
|---|---|---|
| Routing goldens (23 cases over `route.py` and the budget sizer) | `tests/fixtures/routing/` | A rung or budget silently moving |
| Skill-ranking fixtures (15 cases) | `tests/fixtures/skill_ranking/` | A rule change reordering what a worker is given |
| `pr_checkpoint` cases and a real two-checkpoint stack test | `tests/fixtures/pr_checkpoint/`, `tests/test_pr_checkpoint.py` | A merge that misses the base branch |
| PR queue-cleanup corpus (8 cases: stale checkpoint PRs, unresolved review threads, reopen, salvage; decisions `close`, `keep-open`, `reopen`, `salvage`, `needs-human`) | `tests/fixtures/pr_checkpoint/queue_cleanup.json`, `tests/test_pr_checkpoint_queue_cleanup.py` | The merge, retarget, queued and refused paths drifting from the reference decisions |
| Codex triage corpus (12 cases) | `tests/fixtures/codex_triage/` | Findings dropped or kept wrongly |
| MCP recall envelopes | `tests/fixtures/mcp_recall_envelopes.json` | The recall parser regressing to one note |
| Recorded Jev scorer responses (8 bodies: valid, partial, bad index, wrong shape, out of range, malformed) | `tests/fixtures/jev/`, `tests/test_confidence.py` | The `--scorer jev` contract or its per-fact lexicon fallback regressing; no test calls the network |
| CycloneDX 1.5 SBOM and SARIF 2.1.0 scan | `evidence/` | Any script or version drift: CI runs `generate_evidence.py --check` |
| Synthetic CI failure logs and a classifier | `tests/fixtures/ci_logs/`, `scripts/evidence/ci_log_classifier.py`, [docs/ci-troubleshooting.md](docs/ci-troubleshooting.md) | A workflow failure nobody can read |
| Harness compatibility matrix and manifest test | [docs/harness-compat.md](docs/harness-compat.md), `tests/test_harness_manifest.py` | A broken `plugin.json`, `.mcp.json` or hook path |

The SBOM records each script's hash, so after changing a script or the
version run `python plugins/feature-ladder/scripts/evidence/generate_evidence.py`
and commit `evidence/`. See [docs/evidence.md](docs/evidence.md). Everything
here is stdlib Python; nothing calls a model.

---

## Claude Code vs Claude app

| | Claude Code plugin | Claude app skill |
|---|---|---|
| Instructions | the plugin's `commands/`, `agents/`, `references/` | the same files, downloaded at the pinned tag |
| How you start a run | `/model-router:feature`, `:feature:nobs`, `:brainstorm`, `:research` ... | the skill plus the same sub-command names |
| Deterministic routing (`route.py`) and skill selection (`select_skills.py`) | yes | yes, same scripts and rules |
| Intake (ask once, up front) | scoper agent and question cards | same script; the conversation does the scout's work and asks in chat |
| Coordinator | a coordinator agent (Opus 5.5 xhigh by default, or GLM 5.3 or Fable 5.2) | the conversation itself (Opus 5.5 xhigh or Fable 5.2) |
| Workers | plugin agents (`model-router:implementer` ...) | general-purpose subagents given the same agent file as their brief |
| Running and verifying cards (`run_cards.py`, `verify.py`) | yes | yes; cards for Claude subagents are started and verified by the conversation when the Claude CLI is not on the machine |
| Session subagent budget | enforced by a spawn hook | `session_budget.py charge` before each subagent |
| Outside-repo commands | logged by the audit hook; the secret-printing guard is a hook | classified with `irreversible.py classify` before they run |
| GLM tier through OpenRouter, Silk with `feature:nobs` | yes | yes, when the Claude CLI and a key are on that machine |
| Hindsight memory | plugin MCP server, per-repository bank via hooks | `recall.py` with a key, or a Hindsight connector; same bank resolver and write gate |
| Branches, checkpoint PRs, merge with `review: pending` | yes | only in a git repository with `gh` |
| Token ledger and session summary | `SubagentStop` hook records every thread | external workers are recorded; Claude subagents started by the conversation are not |

---

## Repository layout

```
.claude-plugin/marketplace.json        marketplace: feature-ladder
.github/workflows/tests.yml            unittest on ubuntu + windows, then generate_evidence.py --check
evidence/                              sbom.cdx.json, findings.sarif (regenerated, checked in)
docs/                                  evidence.md, harness-compat.md, ci-troubleshooting.md
plugins/feature-ladder/
  .claude-plugin/plugin.json
  .mcp.json                            Hindsight HTTP MCP server (env-driven)
  agents/                              14 agents (13 rungs + scoper)
  commands/                            feature (plus feature/nobs), brainstorm, wrap, scope, route, skills, recall, codex-review, workers
  references/                          prompt text read on demand; commands/feature.md, agents/coordinator.md and skills/orchestration-ladder/SKILL.md are cores of at most 8,192 bytes, enforced by tests/test_prompt_layout.py
  skills/orchestration-ladder/         protocol + handoff contracts + pr_checkpoint.py, irreversible.py, confidence.py, with_secrets.py, verify.py, session_budget.py, external_worker.py, external_coordinator.py, openclaude_runner.py, model_catalog.py (budget levels, prices, balance), session_summary.py, ladder_state.py (one state folder, atomic writes, lock), run_cards.py (runs a plan's cards and prints one JSON summary), quiet.py (one line for a passing check)
  skills/complexity-router/            route.py + intake.py + brief.py + brainstorm.py
  skills/skill-selector/               select_skills.py + skill-rules.json
  skills/worker-contract/              the short contract every worker preloads instead of the full protocol
  skills/hindsight-memory/             memory rules + resolve_bank.py + memory_gate.py
  skills/cross-model-review/           codex_review.py (Codex review + adversarial tests)
  scripts/evidence/                    generate_evidence.py (SBOM + SARIF), ci_log_classifier.py
  scripts/bench/                       ladder_bench.py (fixed cards through the real worker path)
  tests/                               unittest suite; fixtures/ holds the golden corpora
  hooks/                               bank resolution and memory gate, session budget and spawn rules, retain gate, token ledger, outside-repo audit log
  hindsight/                           self-host env, start script, round-trip test
claude-app/model-ladder-router/        the Claude app skill: a bootstrap that fetches and follows the plugin
```

Run the whole suite with
`python -m unittest discover -s plugins/feature-ladder/tests`.

---

## Known limits

- The `fable` model must be available on your account for the Fable rungs. If
  it isn't, change those agents' `model:` lines.
- Claude Code documents that preloaded agent skills are separate from the
  `Skill` tool, so the protocol skills should still load with `Skill`
  disabled. Confirm this on your first run by asking an agent whether its
  orchestration protocol is in context.
- The audit hook matches command patterns; it is a log, not a sandbox. A
  production write hidden inside a script whose name doesn't look like a
  migration isn't labelled by it, and a step on a target it can't recognise
  is labelled as production. The `review: pending` list is only as complete
  as those patterns.
- `finish` merges every stack entry into your base branch and retargets
  stacked PRs on the way. The GitHub retarget path is covered by a test
  against a mocked `gh`, not a live repository. If an earlier PR is only
  queued and GitHub then refuses a later one (checks still pending, branch
  protection, a conflict), the report says which and the rest stays open;
  merge or fix it yourself.
- Subagents have a fixed startup cost. Acceptance checks therefore run through
  `verify.py` rather than a mechanic; for other very small jobs, running them
  directly can be cheaper than delegating.
- The Codex second opinion requires the Codex CLI (`npm install -g @openai/codex`)
  signed in with `codex login`. A review takes a few minutes; it is bounded by
  `FEATURE_LADDER_CODEX_TIMEOUT` (default 570 seconds, just under Claude Code's
  10-minute command limit). Set `FEATURE_LADDER_CODEX_MODEL` /
  `FEATURE_LADDER_CODEX_EFFORT` to override Codex's model or reasoning effort.
- Only Claude Code and the Claude app are supported harnesses. Codex,
  OpenCode, Zed, dmux and generic agent surfaces are listed as untested in
  [docs/harness-compat.md](docs/harness-compat.md).
- OpenClaude agents (`openclaude_runner.py`) run without the plugin's hooks:
  the outside-repo audit log does not see their commands, and their tokens
  reach the ledger as one OpenRouter charge per fanout or team, not per agent
  (OpenClaude reports no token counts for OpenRouter models).
- Gemini is deliberately not integrated through a consumer subscription:
  Google's Antigravity FAQ says wrapping its CLI in third-party coding agents
  isn't supported on consumer plans. Use a paid Gemini API key for that.
- On Hindsight Cloud, Vectorize chooses the model for Hindsight's own
  extraction. The per-operation model pinning applies to self-hosted servers.

---

## Releases

| Version | What changed |
|---|---|
| **v1.24.1** | Claude takes every implementer card and coordinates by default; OpenRouter and Silk keep the mechanic and evidence cards. Every implementer card, score 4-6 included, runs on Sonnet medium (the 4-6 band no longer goes to GLM 5.3 Flash), so `route.py` gives `provider: glm` to mechanic cards only. `--no-bs` is capped at the same tier: Silk Compute takes mechanic cards (DeepSeek V4.1 Flash 1017 Fast) and no implementer card, so the DeepSeek V4.1 Flash 1017 and Kimi K3.1 Pro routes, and the rule that a `--no-bs` card whose `provider` said `claude` still ran externally, are gone. The default coordinator is Opus 5.5 at xhigh effort: the up-front question lists it first (recommended), then GLM 5.3 and Fable 5.2, and GLM 5.3 coordinates only when asked for (`--orchestrator glm` or the answer). Opus is still the fallback when OpenRouter refuses a GLM run. An explicit `--model` or a `providers.json` override works as before. |
| **v1.24.0** | The plugin's command namespace is `model-router`, with new `feature:nobs` and `brainstorm` commands (`--no-bs`, `--brainstorm` and `--from-brainstorm` on `feature` still work as aliases). Leaner workers: per-card MCP servers picked by `mcp_rules` in `skill-rules.json` (at most 2, default none), an external worker's child session loads none of the user's MCP servers and no skill listing, the skill budget for implementers and evidence collectors is 6,000 characters (the top skill is cut at a heading boundary instead of dropped), and turn caps follow the feature's size. New `run_cards.py` (one command runs a whole plan of cards, then verify, and prints one JSON summary), `intake.py go` (scan, recall, decide, apply and card in one call) and `quiet.py` (one line for a passing check, the last 40 lines for a failure). Prompt cores of at most 8 KB. New session-summary columns: `Ctx/turn`, `Write %`, `Budget`, a weighted-tokens line per feature and first-pass acceptance per score band. The Claude app skill now fetches the plugin at the pinned tag and follows its files. The optional Rust build of the audit hook is removed; the hook is the Python `guard_irreversible.py` again. |
| **v1.23.0** | Recall on every card, budget levels, and a summary that prices every thread. A card with no `Memory:` line now gets the filtered Hindsight recall on every path, not only the OpenRouter worker: a Claude rung dispatched by the GLM orchestrator, an OpenClaude fanout, and the lead of an OpenClaude team (which copies the facts onto its cards); with no saved recall the runner recalls once through `recall.py`, and a card with no memory says why. New `model_catalog.py`: a `budget` level (`low`, `standard`, `high`) picks the best model each rung can afford, a named model still wins, and a card whose model OpenRouter no longer serves moves to the next-best one. At `standard` the T1 evidence collector moves from Inkling to Inkling 2 Small (same pass rate on the benchmark at about a fifth of the cost); `high` keeps Inkling. New `session_summary.py`, printed by `feature` and `wrap`: one row per thread with what it cost, the OpenRouter balance, and the Hindsight status. New `ladder_bench.py`: five fixed cards through the real worker path. `--brainstorm` runs an `unconventional-thinking` pass on every open detail and asks its one alternative last, labelled, never as the recommendation. Fixed: the coordinator's own cost share counted OpenClaude cards as its own; three memory tests read a Hindsight key saved in the Windows user environment. |
| v1.22.0 | GLM 5.3 coordinates. The orchestrator question offers GLM 5.3 (the full model, `z-ai/glm-5.3`, through OpenRouter) or Fable 5.2, and GLM 5.3 is the answer when nothing is picked; Opus 5.5 xhigh stays as `--orchestrator opus`, takes GLM's place in the question when OpenRouter is not set up, and is the automatic fallback when OpenRouter refuses. New `external_coordinator.py`: `run` starts the coordinator as a child `claude -p` on OpenRouter with no Agent tool (hooks and scripts as before), `dispatch` runs the Claude rungs it routes to on your own Claude sign-in under the same budget and spawn rules, `check --probe` checks the setup. T1, the evidence collector, runs on Thinking Machines' Inkling (`thinkingmachines/inkling`) through OpenRouter (router provider `inkling`, read-only tools, web through WebFetch or `curl`), Haiku medium when OpenRouter is off; `--researcher` and `/model-router:research` use it. The Claude app keeps Opus or Fable for its own coordination (`intake.py decide --app`) and gets Inkling for T1. New `openclaude_runner.py`: Claude starts many OpenRouter agents at once through OpenClaude (`oc`): `fanout` runs several cards in parallel, one OpenClaude agent each, and `team` gives a GLM 5.3 lead an Agent tool whose agents are routed to their own OpenRouter models, both under the session budget (a PreToolUse hook gates the team) |
| v1.21.0 | From brainstorm to feature, with the architecture in memory. `--brainstorm` asks as many questions as it takes: no cap on the first round (it was 40), the sheet's 30 details are a floor the scout adds to, and follow-up rounds (`brainstorm.py followup`, `refine`; at most three, all before anything is built) settle details still open and the ones your answers called for. `brainstorm.py remember` stores the settled architecture in Hindsight as one `` `arch:<detail>` `` decision per detail, outside the per-session cap and tagged `architecture`, before the first feature runs. `recall.py` and `confidence.select_relevant` give each later feature the architecture decisions in its area (up to four, newest per detail, apart from the five usual facts), so the relevance filter no longer drops them for requests that share no word with them. A defined app ends with one hand-off question (it replaces the up-front "what to build" question): implement every feature now, the first only, or not now; "now" takes the same path as `/model-router:feature --from-brainstorm [app-slug] [feature-id]`, which (also in the app skill) builds a concluded brainstorm's queue with no request text and no questions; `brainstorm.py next --app/--feature/--build` is the hand-off. `memory_gate.py flush --emit` now prints the exact `retain_calls` for the app's connector. Fix: a memory naming a file in a dot-folder that exists (`.github/workflows/ci.yml`, `.claude/...`) was dropped as stale by v1.20.0's recall filter. |
| v1.20.0 | Hindsight in every mode, and only relevant facts. `recall.py` is the one read for feature runs, `--brainstorm` (the scout now recalls), `--researcher`, `/model-router:research`, `/model-router:recall` and the app: it recalls once (the coordinator reuses the scout's), keeps only facts that name the work's files or two distinctive words of the request, drops duplicates and memories whose paths are gone, and prints at most five as the `Memory:` line, so no model reads the raw recall. Recall uses `tags_match: any_strict` (plain `all` also returned every untagged memory in the bank) over `project:<repo>` and `project:<folder>`, so clones in differently named folders share memory. `confidence.py` counts only relevant memories, and GLM cards no longer get unrelated memories as filler or Hindsight tools. The key is read from the environment, `.env` files or the Windows user variables, and session start says plainly when memory is off; a cached "no bank yet" is re-checked. Queued memories are written by a detached script when a session ends or starts (never during a run), not only at `wrap`. Another Hindsight server of yours is left alone outside a run. |
| v1.19.0 | `--brainstorm` on `feature` and in the app skill: every application and architecture detail of the whole app (30 on the sheet, plus any the scout adds) is settled at the very front in one round of questions, then the app is split into a feature queue in build order and each feature runs as a normal atomic run with only its own details on its cards. `brainstorm.py` (scan, decide, apply, features, next, done, context) costs no model tokens; the phase adds no agent beyond the Sonnet scout, and the session subagent budget still stops the queue. Also: a recall the hook later refuses no longer uses up one of the run's three (`memory_gate.commit_recall`), and `abort` frees the run's saved intake for reuse. Optional Rust build of the outside-repo audit hook (`hooks/guard-rs`, `build_guard.sh`): same decisions and `run.json` bytes as the Python hook, about 185 ms down to 60 ms per Bash call on Windows, and it hands every call back to Python once the Python reference changes |
| v1.18.0 | `--no-bs`: for one run, the cheap tier runs on [Silk Compute](https://silkcompute.com/docs/claude-code)'s open-weight models, each on a tier it can handle (DeepSeek V4.1 Flash 1017 Fast for mechanic cards, DeepSeek V4.1 Flash 1017 for implementer cards up to score 6, Kimi K3.1 Pro for implementer/medium 7-14; T3 and up stay on Claude), with a busy-model fallback, the key from `SILK_API_KEY`, a `.env` or Secret Manager, and cost from the Silk balance. Never a saved setting. The Claude app skill has the switch too: `intake.py card --no-bs` routes the card and prints a runner command that carries `--no-bs`, and `external_worker.py run --no-bs` runs it on Silk without a `run.json`. The research brief labels the Silk models with `brief.py build --no-bs` |
| v1.17.0 | A review of every script, fixed test-first. **Sessions:** `/model-router:wrap` loads again (its frontmatter was invalid YAML, and the guard test skipped values starting with `[`); `finish` and `abort` return to the base branch, so the second feature of a session lands on it instead of on the first feature's branch; `start` refuses over an active run; wrap reviews from `session_base_sha`. **Secrets:** the audit log redacts secret values before storing them, the deny rule's bypasses (`NAME_API_KEY=...`, quoted `.env`, `printenv NAME`) and false positives (`.env.example`, `--set-secrets=`) are closed, `hindsight.env` is ignored wherever it sits, and `git add -A` no longer sweeps `.env`/`.pem` files into a commit. **Environments:** a Firebase project like `backstage-prod` or `latest-app` is production, not non-production. **State:** one `ladder_state.py` gives every script and hook the same state folder (the main checkout, also from a linked worktree), atomic writes and a lock; an unreadable `session.json` denies spawns instead of meaning "no budget", parallel spawns cannot overspend, a retry with the same slug starts clean, a second window does not reset a running feature's budget, and agents from outside the ladder are not charged outside a run. **Memory:** a bank is created by the first memory write, not by opening a session, and stores facts verbatim (`resolve_bank.py --configure` for older banks); a write is recorded only after it happened; lines over the 12-per-session cap stay queued; recall leaves out Hindsight's `observation` copies and is not rewritten when it already carries the printed arguments. **Ledger:** usage is counted once per API message (it was 1.5-5x too high) and only for the run's own subagents. **Windows:** checks run in Git Bash, timeouts stop the whole process tree, output cannot crash on a cp1252 console, `.cmd` shims work, and the hook launcher starts Python once (a Bash-call hook went from about 650 ms to 350 ms). **Routing:** the implementer's skill budget fits the debugging and test-first skills together (20,000 characters); recommended intake options land in the router's own bucket; the design question is reachable; keyword matching sees plurals and derived forms; an intake is used up when a run starts from it and stale ones are skipped; a scan makes 6 git calls, not 18. **Other:** Codex review enforces its timeout and its guard sees deleted and renamed files; a failed external worker returns a failing exit code and gives its budget slot back; README and LICENSE copies are checked for equality; the fixture generators moved to `scripts/fixtures/` with `--check`; CI has a time limit and cancels superseded runs |
| v1.16.0 | The orchestrator is your pick, asked up front once per session: Opus 5.5 xhigh or Fable 5.2 runs the coordinator (`--orchestrator fable\|opus` answers in advance; a hook denies a Fable coordinator you did not pick). `select_skills.py --scan` rescans every installed skill into a deterministic catalog with a coverage report; multi-line descriptions and plugin manifest names (`dak:`) are read correctly; the shipped rules were refreshed against the rescan (22 rules for skills that are gone removed, 3 retargeted, 20 added) |
| v1.15.2 | The `orchestration-ladder` skill and the `/model-router:feature` command have valid frontmatter again: both descriptions held an unquoted `review: pending`, which is invalid YAML, so a strict parser rejected the whole block and the skill was dropped; both are quoted, and `test_skill_frontmatter.py` now checks every skill, agent and command for the same mistake |
| v1.15.1 | Windows CI: the research-brief round-trip test compares resolved paths, so an 8.3 short temp path (`RUNNER~1`) no longer fails it; README gains an At a glance section |
| v1.15.0 | `--researcher` switch and `/model-router:research`: a brief of what a feature wants from the codebase, qualitative per-agent cost labels (never a number) and what to expect; the Fable integrator has coding tools and returns an Evidence Packet; the Jev confidence scorer gets an indexed contract, lexicon-scale anchors, per-fact fallback and an injectable transport with recorded fixtures |
| v1.14.0 | PR queue-cleanup reference corpus: 8 stale-PR, review-thread, reopen and salvage cases with a fixed decision vocabulary, 6 of them asserted against `pr_checkpoint.py`'s merge path |
| v1.13.0 | `finish` merges every stack entry into the original base and retargets stacked PRs; the integrator's diff includes uncommitted, untracked and earlier-checkpoint work; `confidence.py` decodes MCP recall envelopes so each memory keeps its tag; README rewritten around requirements and evidence |
| v1.12.0 | OpenRouter cards carry `Memory:`, `Bounds:` and the output contract; deterministic evidence corpora, SBOM/SARIF with a CI check, CI failure logs, harness matrix; OpenRouter documented as a requirement |
| v1.11.0 | Ungated runs, the confidence surface, Fable only as integrator |
| v1.10.0 | Atomic feature runs, session subagent budget, GLM by default, gated memory |
| v1.9.0 | GLM 5.3 Flash worker rung through OpenRouter |

Full notes on each [GitHub release](https://github.com/jakemctigue/feature-ladder/releases).

## License

[MIT](LICENSE) © 2026 Jake McTigue

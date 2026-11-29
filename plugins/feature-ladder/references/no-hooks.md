# Sessions without feature-ladder hooks (read when the session has no hooks, for example the Claude desktop app without the plugin's hooks running)

Hooks normally enforce the session budget, write memory when a session ends
and audit outside-repo commands. Without them you do these steps by hand, with
the plugin's own scripts (`S` below is `${CLAUDE_PLUGIN_ROOT}/skills`; `python`
if that is the interpreter). The rest of the run is unchanged.

## Who orchestrates

You, the conversation, are the orchestrator and cannot change your own model.
If you are not the model the user picked (`orchestrator.label`; Opus needs
effort xhigh), say so once, in one line, with what to switch the model picker
to, and carry on coordinating as you are unless they switch. Never start a
Fable subagent to coordinate. If `orchestrator.key` is `glm` (a session the
plugin started in this repository), say once that GLM 5.3 coordinates only in
Claude Code and carry on as you are. In such a session the orchestrator
question is Opus 5.5 xhigh or Fable 5.2 (`intake.py decide --app` asks it
that way); always ask it, never pick Fable for the user.

## Session budget: charge before every spawn

Once per conversation (a conversation is one coding session), run
`python3 S/orchestration-ladder/scripts/session_budget.py new` so the
session's subagent budget is asked again.

**The session budget is a hard stop.** This session has no hooks, so before
starting ANY subagent run
`python3 S/orchestration-ladder/scripts/session_budget.py charge --agent <role> --model <model>`.
Exit 4 means the budget is spent (or the spawn is one a feature never makes):
do not start it; finish with what you have and say what is left. You, the
conversation, are the coordinator and are not counted.

## Running a card by hand

When the route's `runner.kind` is `external` (the route's `provider` is `glm`
and the Claude CLI and an OpenRouter key are present on this machine, or a
`--no-bs` card, whatever its `provider`), write the Task Card to
`runner.card_file` and run `runner.command` in the shell instead of starting a
subagent: it launches a child `claude -p` on GLM 5.3 Flash through OpenRouter
(key from Google Secret Manager or `OPENROUTER_API_KEY`), checks the session
budget itself, and prints the Evidence Packet. A T1 evidence card (`provider`
`inkling`) runs the same way on Inkling with read-only tools. Exit 3:
OpenRouter unavailable, start the routed Claude subagent instead (Haiku medium
for T1). Exit 4: the session budget is spent. Otherwise (`runner.kind`
`subagent`) start the routed Claude subagent; the runner's `note` says why the
cheap tier was not used.

## Memory when the scripts cannot reach Hindsight

`recall.py` is the only read, in every mode. If it prints `mcp_fallback`
instead (no key here, or no network to Hindsight) and this session has
Hindsight tools from a connector:

1. If the connector is multi-bank (`list_banks` exists): run
   `python3 S/hindsight-memory/scripts/resolve_bank.py --candidates`
   (if it reports `"is_git": false`, use the connector's default bank and go
   to 3), call `list_banks` with `query` set to the project name (and the
   repo name if it differs), save the results to `.feature-ladder/banks.json`
   as `{"banks": [...]}`, and run
   `python3 S/hindsight-memory/scripts/resolve_bank.py --choose .feature-ladder/banks.json`.
   `action: create` means the bank does not exist yet: skip recall (there is
   nothing to find); it is created by the first write below with
   `create_bank` (`bank_id`, a `name` of `owner/repo`, a `mission` describing
   the codebase's engineering memory) and then `update_bank` with the
   `config_updates` it printed (if refused, carry on).
2. Pass that `bank_id` on every Hindsight call.
3. Make ONE `recall` with exactly the `mcp_fallback` arguments, save the
   result to `.feature-ladder/recall.json`, and run `recall.py` again with
   the same `--query` and `--paths` and `--from .feature-ladder/recall.json`.
   Never `reflect`, knowledge pages or bank edits.

If there is neither a key nor a connector, say once that memory is off and
why (the `memory` line says it), and do not invent recalled context.

## Memory writes: flush after every feature

None during a feature. After each feature, queue the worker's memory
candidates that a future task could act on:
`python3 S/orchestration-ladder/scripts/session_budget.py remember --line "[kind] fact" ...`
(kind: decision, convention, pitfall, interface, test-strategy; name the
path, identifier or command). The gate refuses summaries, narration, vague or
duplicate lines; drop those, do not rewrite them. Then write the queue right
away, because a conversation has no end the scripts can see:
`python3 S/hindsight-memory/scripts/memory_gate.py flush` (no model). If it
fails (no key or no network) and a connector is present, run
`memory_gate.py flush --emit` and make one `retain` per entry of
`retain_calls`, with exactly those arguments (`context: feature-ladder`, tags
`project:<repo>`, then `feature:session` or, for a brainstorm's architecture,
`architecture`, then the kind). Lines under `deferred` are over the
12-per-flush cap and stay queued; the architecture (`architecture` in the
output) is written outside that cap. For a brainstorm, `B remember --no-flush`
and write the architecture to memory right away with `memory_gate.py flush`.
No scribe subagent, no summaries.

## End of the session (only when the user says it is done, or asks for a review)

- **Review**, only if asked: run the Codex review once over the whole
  session's diff
  (`python3 S/cross-model-review/scripts/codex_review.py review --base <session base> --flags auto`,
  official Codex CLI signed in on this machine; `<session base>` is
  `session_base_sha` in `.feature-ladder/run.json`) and report the findings; each
  confirmed bug becomes its own feature request. A Fable second opinion only
  if the user asks for one.
- **Memory**: anything still queued, with `memory_gate.py flush` (see above).
- **Summary**, always: run
  `python3 S/orchestration-ladder/scripts/session_summary.py`
  and show its output as it is: one row per thread (each worker card, with
  its model, where it was billed and what it cost), the OpenRouter balance,
  and the Hindsight status (Hindsight Cloud has no balance endpoint; the
  summary says where the balance is shown). Add `--slug <slug>` after a
  single feature. Never retype its numbers.
- `python3 S/orchestration-ladder/scripts/session_budget.py close`.

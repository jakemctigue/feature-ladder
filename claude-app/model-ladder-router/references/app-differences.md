# App differences (a session with no plugin, no hooks, no plugin subagent types)

Apply these over the plugin's files. `ROOT` is the fetched plugin folder;
`S` is `ROOT/skills`; `python3` is `python` where that is the interpreter.
Where a plugin file says `${CLAUDE_PLUGIN_ROOT}`, read ROOT.

## No hooks: three jobs by hand

- **Budget.** Before ANY subagent run
  `python3 S/orchestration-ladder/scripts/session_budget.py charge --agent <role> --model <model>`.
  Exit 4 means stop: do not start it; finish with what you have and say what is
  left. You, the conversation, are not counted.
- **Outside-repo commands.** Classify each yourself first:
  `python3 S/orchestration-ladder/scripts/irreversible.py classify "<command>"`.
  Run and log what it allows; the only refusal is a command that prints a secret.
- **Memory.** Queue candidates with `session_budget.py remember --line "[kind] fact"`,
  and after each feature run `python3 S/hindsight-memory/scripts/memory_gate.py flush`.
  If that fails and a Hindsight connector is present, run `flush --emit` and make
  one `retain` per entry of `retain_calls`, with exactly those arguments.

## No plugin subagent types

Where a plugin file says `Agent(subagent_type="model-router:<agent>", ...)`,
start a general-purpose subagent with the model and effort from the route. Its
prompt is, in order: the body of `ROOT/agents/<agent>.md` without its
frontmatter; the Task Card; the "Skills for this task" block; and the line
"Read the skills file named above before anything else. Do not invoke the Skill tool."
If this session cannot start subagents, tell the user the rung, model, effort
and skills to switch to, and stop there.

## The coordinator is this conversation

Do not start a coordinator subagent or run `external_coordinator.py run`.
Follow `ROOT/agents/coordinator.md` yourself, its loop included (the one
`run_cards.py run --plan` call). The orchestrator question offers Opus 5.5
xhigh or Fable 5.2 (`intake.py decide --app`, `brainstorm.py decide --app`);
always ask it and never pick Fable for the user. This app cannot change a
running conversation's model: if you are not the model picked, say once what
to switch the model picker to, and carry on.

- Where `references/handoff.md` builds the coordinator's prompt and starts
  it, build the prompt and stop there: it is your own brief.
- If the stored orchestrator is `glm` (a run the plugin started in this
  repository), say once that GLM 5.3 coordinates only in Claude Code and
  carry on as you are.
- `run_cards.py` runs a `"runner": "plan"` card through the `claude` CLI. If
  that CLI is not on this machine, keep such cards out of the plan: charge the
  budget, start the subagent yourself as described above, then run
  `python3 S/orchestration-ladder/scripts/verify.py run --id <id> --check "<cmd>" --scope <paths> --changed <files> --score <n> --size <S|M|L>`
  (exit 0 accepts; exit 1 or 2 re-dispatch once with the failure, then one
  band up once, then report `partial`).

## The intake scout

Where the plugin dispatches the scoper agent, do its work yourself: scan the
repo, read the files, settle the fields. Or run
`python3 S/complexity-router/scripts/intake.py go "<request>" --fields '<json>' --app`.

## External workers

When the route's `runner.kind` is `external` (a mechanic card on GLM through
OpenRouter, or on Silk with `--no-bs`), run `runner.command` exactly as printed. Exit 3 means
OpenRouter or Silk is unavailable: start the routed Claude subagent instead.
Exit 4: the budget is spent.

## Hindsight

`recall.py` needs `HINDSIGHT_API_KEY`. If it prints `mcp_fallback` and the
session has a Hindsight connector:

1. If the connector has `list_banks`: run `resolve_bank.py --candidates`
   (`"is_git": false` means use the default bank), call `list_banks` with the
   project name as `query`, save `{"banks": [...]}` to
   `.feature-ladder/banks.json`, run `resolve_bank.py --choose` on it, and
   pass the `bank_id` on every call. `action: create` means skip recall.
2. Make ONE `recall` with exactly the `mcp_fallback` arguments, save it to
   `.feature-ladder/recall.json`, and re-run `recall.py` with the same
   `--query` and `--paths` plus `--from .feature-ladder/recall.json`.
   Never `reflect`, knowledge pages or bank edits.

No key and no connector: say once that memory is off and do not invent context.

## Git and pull requests

Use `pr_checkpoint.py` only when the work is in a git repo and the `gh` CLI is
present. Otherwise skip the branch and PR steps and say so.

## End of the session

Only when the user says it is done or asks. Run
`python3 S/orchestration-ladder/scripts/session_summary.py` and show its
output as printed; flush memory (above); then
`python3 S/orchestration-ladder/scripts/session_budget.py close`. Run the
Codex review (`S/cross-model-review/scripts/codex_review.py`) only if the user
asks.

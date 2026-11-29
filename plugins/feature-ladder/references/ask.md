# Ask (step 2 of commands/feature.md; read unless `--auto`)

From the scout's `decide` output:
1. Show a short summary: the predicted rung in one line, then the assumed
   values as one compact line each (`field = value - evidence`). Nothing more.
2. Ask with AskUserQuestion, at most 4 questions per call, in this order:
   `decisions` (the two session questions first when present, each asked
   once per coding session: `orchestrator` - which model runs the
   coordinator, Opus 5.5 xhigh (recommended), GLM 5.3 or Fable 5.2; skip it when `--orchestrator`
   was given - then `session_agents`, how many subagents the whole session
   may spawn - Small 1-2, Medium 3-4, Large up to 8; then `workspace`), then
   `questions`. There is no "live changes" question: outside-repo steps run
   and are logged.
   Use each item's `header`, `question` and option `label`/`description` as
   given. Keep the recommended option first.
3. Map each answer back to the option's `value` (for `decisions`, record the
   chosen label). If the user typed their own answer, translate it into the
   field's value and add a note saying so.
4. If the user chose **Stop** for uncommitted changes, stop here.

Example of step 3's one-line message: "Orchestrator Opus 5.5 xhigh. Size S: one Sonnet medium
worker, no design, no review. 3 of 4 session subagents left. Merges when
green, labelled review: pending. Running now."

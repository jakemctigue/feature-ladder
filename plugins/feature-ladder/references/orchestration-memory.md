# Memory (orchestration-ladder; read when you recall, queue or flush memory)

Every mode reads memory the same way: one `recall.py` call per feature (the
scout's, reused by the coordinator), which recalls this repo's bank (project
tags, `any_strict`, at most 1000 tokens), saves it to
`.feature-ladder/runs/<slug>/recall.json` for `confidence.py`, and prints
the `Memory:` line with only the facts that bear on the work (stale,
duplicate and off-topic memories dropped, at most 5). No model reads the raw
recall. No `retain` during a run: the coordinator queues `[kind] fact` lines
with `session_budget.py remember`, the memory gate refuses summaries and
vague lines, and the queue is written by `memory_gate.py flush` (no model)
when the session ends, when the next one starts, or at
`/feature-ladder:wrap`. Details: hindsight-memory skill.

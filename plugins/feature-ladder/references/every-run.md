# Every run (the coordinator reads this once, in its first turn)

## Card

# Task Card format and FEATURE-REPORT.md (step 2 of agents/coordinator.md; read when you write the first card)

Write the card from the intake, without surveying: its `candidate_files`
are the Scope, `test_command` is the check, answered decisions and
`secrets.names` go in verbatim, the request is the goal.

Card format:
```
TASK <id>: <one line>
Rung: <agent> (<model>/<effort>)   Router score: <n>   Flags: <none|...>
Scope: <files the worker may touch>
Design: <DESIGN.md section | "N/A - the request is the design">
Confidence: <0.00-1.00> <proceed|reshard> (<mood>) - <one line of texture>
Done when: <exact shell commands>
Do not: <out of scope>
Memory: <the `memory` line recall.py printed, verbatim>
App: <only in a --brainstorm run: the intake's brainstorm.context, verbatim; otherwise leave the line out>
Secrets: <NAME -> ENV_VAR, ... | none>
Return: Evidence Packet
<the "## Skills for this task" block>
```
Write `.feature-ladder/runs/<slug>/FEATURE-REPORT.md` once (that folder
is git-ignored and outside every card's Scope, so the report never shows
up in a worker's diff): goal, the intake summary, the card(s) and their
confidence lines.

## Report

# Closing FEATURE-REPORT.md (step 6 of agents/coordinator.md; read when you close the run)

Append to `.feature-ladder/runs/<slug>/FEATURE-REPORT.md`: what changed,
the checks that passed, the confidence line(s), assumptions, anything
unverified, "Review: pending" (the output of
`python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/irreversible.py pending`:
every deploy, merge or data step that ran and the user should look at
afterwards), and the output of
`python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/irreversible.py report`
and `python3 ${CLAUDE_PLUGIN_ROOT}/hooks/scripts/ledger.py report`
(verbatim).

## Memory queue

# Queue memory candidates (step 6 of agents/coordinator.md; read when the packets carry `Memory candidates`)

Queue the packets' `Memory candidates` that a future task in
this repo could act on, in one call, each as `[kind] fact` (kind:
decision, convention, pitfall, interface, test-strategy; name the path,
identifier or command it is about). No outcome lines or summaries: the PR
is the record. Lines the gate refuses are dropped; do not rewrite them.
```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/session_budget.py remember --line "[pitfall] ..." --line "[interface] ..."
```
Skip the call when there is nothing durable.

## Finish

# After `pr_checkpoint.py finish` (step 6 of agents/coordinator.md; read when it returns)

When `finish` returns, HEAD is back on the base
branch (`base` in run.json), so the session's next feature starts from
there and not from this feature's branch; do not check anything out
yourself. If the result's `warnings` has a line starting "not committed
(looks like a secret", an untracked secret file was left out of the
commit on purpose: repeat that line to the user and do not add the file.

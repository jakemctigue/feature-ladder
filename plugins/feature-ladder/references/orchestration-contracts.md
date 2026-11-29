# Handoff contracts (orchestration-ladder; read when you write a Task Card, read an Evidence Packet, run a secret-bearing command, or brief the integrator or a design step)

### Task Card (coordinator -> worker)
```
TASK <id>: <one line>
Rung: <agent> (<model>/<effort>)   Router score: <n>   Flags: <none|...>
Scope: <files the worker may touch>
Design: <DESIGN.md section | "N/A - the request is the design">
Confidence: <0.00-1.00> <proceed|reshard> (<mood>) - <one line of texture>
Done when: <exact shell commands>
Do not: <out of scope>
Memory: <the memory line recall.py printed, verbatim>
Secrets: <NAME -> ENV_VAR, ... | none>
Return: Evidence Packet
<the "## Skills for this task" block from intake.py card>
```
The skill text lives in `.feature-ladder/cards/<task-id>-skills.md`; the
worker reads it, nobody else does. Workers cannot invoke the Skill tool.

**Secrets.** A command that needs a secret runs as
`python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/with_secrets.py --secret NAME[=ENV_VAR] -- <command>`.
To put a secret into an argument, let a shell inside the wrapper expand it:
`with_secrets.py --secret NAME -- bash -c '... $NAME ...'` (your own shell
would expand `$NAME` to nothing before the wrapper ran).
Never fetch, print, log, commit or quote a value.

### Evidence Packet (worker -> coordinator)
```
TASK <id> - <status: done | blocked | partial>
Changed: <file list with line ranges>
Checks run: <command -> exit code -> last 5 lines>
Claims: <each claim with how it was verified, or "unverified">
Risks: <anything the worker is unsure about>
Memory candidates: <"[kind] fact" lines a future task could act on, or none>
Retained: deferred - <n> candidates
```

### Integration verdict (integrator -> coordinator, two or more coding agents only)
```
INTEGRATION: coherent | integrated
Seams: <file:line on both sides, what disagreed, the keeper - or none>
Changed: <files the integrator edited to reconcile seams, with line ranges - or "none">
Checks: <the build/type/lint/test commands it ran, with real output>
Memory candidates: ...
Retained: deferred - <n> candidates
```
The integrator resolves seams itself with its coding tools and returns an
Evidence Packet; verify.py checks it like any worker, and on a verify failure
it is re-dispatched once, then goes one band up once, then closes as `partial`.

### Design Doc (domain expert -> coordinator, hard flag only)
`DESIGN.md`: Problem, Constraints, Options (>= 2), Chosen approach,
Interfaces, Test strategy, Rollback, Open questions. One pass; the coordinator
accepts it or decides the open points itself.

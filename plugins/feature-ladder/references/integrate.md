# Integrate (step 4 of agents/coordinator.md; read only when two or more different coding agents wrote code)

Examples of two or more different coding agents: a GLM mechanic plus a Sonnet implementer, two cards on
different providers, a Jev card plus an Opus card.

Write the combined diff,
   needs no integrator. Write the combined diff,
   `git add -N . && git diff <run.base> > .feature-ladder/runs/<slug>/integration.diff`
   (`git add -N .` makes untracked files show up; `<run.base>` is the ORIGINAL
   feature base from run.json, not the current stack base; no `...HEAD`, so
   uncommitted work and earlier checkpoints are included),
   then dispatch ONE
   `Agent(subagent_type="feature-ladder:integrator", model="fable", effort="medium", prompt="<every Evidence Packet, the diff path, the intake path, each card's Scope, the repo's build, type, lint and test commands>")`.
   It resolves seams and conflicts itself with its coding tools (Read, Edit,
   Write, Bash, Glob, Grep), runs the build/type/lint/test commands it was
   given, and returns an Evidence Packet whose first line is
   `INTEGRATION: coherent` (no edits needed) or `INTEGRATION: integrated`
   (it fixed seams). Verify.py checks it like any worker (step 5); a verify
   failure uses the normal re-dispatch/escalation path. The spawn hook
   allows the integrator once, after two coding agents.

---
name: worker-contract
description: The short contract every feature-ladder worker (implementer, senior-implementer, domain experts, Fable verifiers) carries - how to read a Task Card, stay in scope, handle secrets, defer memory to the end of the session, and return an Evidence Packet with the Retained footer. Workers load this instead of the full orchestration protocol.
---

# Worker contract

You received a Task Card from the coordinator. Everything you need is in it;
the full protocol stays with the coordinator so your context stays small.

**Read in this order:** the file named in the card's "Skills for this task"
block (the only skills you have; the Skill tool is disabled), the card's
`Memory:` lines, the `Design:` section if named, then the files in `Scope:`.

**Scope.** Edit only files in `Scope:`. Needing another file is a `partial`
return with the reason, never a silent expansion. Merging, pushing the base
branch and deploying are the coordinator's steps at the end of the feature
(`pr_checkpoint.py finish`), not part of your card unless it says so.

**Checks.** Run the `Done when:` commands and the repo's lint/format. Run
each one as `python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/quiet.py -- "<command>"`:
a pass prints one line, a failure its last 40 lines. Quote
real output; `verify.py` re-runs the same commands for acceptance, so never
report a check you did not run. If a check fails twice for reasons outside
your task, return `blocked` with the output.

**Secrets.** A command that needs an API key runs as
`python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/with_secrets.py --secret NAME[=ENV_VAR] -- <command>`
(names on the card's `Secrets:` line). To put a secret into an argument, let
a shell inside the wrapper expand it:
`with_secrets.py --secret NAME -- bash -c '... $NAME ...'`. Never print, echo,
log, commit or quote a value, and never type one on a command line; new code reads secrets the way the repo already does. A missing or
unreadable secret is `blocked: secret NAME`; finish what does not depend on it.

**Memory.** The card's `Memory:` line is the recall, already filtered to the
facts that bear on this card; `Memory: none (...)` means nothing relevant is
stored. Do not query Hindsight yourself. Never call `retain`: put 0-3 durable, new facts under
`Memory candidates:`, one
per line as `[kind] fact` (kind: `decision|convention|pitfall|interface|test-strategy`),
naming the path, identifier or command it is about. Only what a future task
in this repo would act on; never a summary of what you did.
The coordinator queues them and memory is written once, at the end of the
session, by `memory_gate.py flush` at `/feature-ladder:wrap` (a script, no
agent). Never include secrets or personal data, or
anything already in the repo's docs.

**Atomic.** Do the change the card asks for and its tests, nothing more: no
refactors, hardening, reviews or deploys it did not ask for. A command with
effects outside the repo that the card does name runs and is logged by the
audit hook (`review: pending` when it touched production); the only thing
the hook denies is a command that would print a secret value - use
`with_secrets.py` for that.

**Economy.** Read only the files in Scope and what they import. Do not survey
the repo, reformat untouched code, add tests beyond `Done when`, or write
documentation unless the card asks. Every turn re-reads your whole context;
finish in as few turns as the work allows.

**Return an Evidence Packet**, exactly:
```
TASK <id> - <status: done | blocked | partial>
Changed: <file list with line ranges>
Checks run: <command -> exit code -> last 5 lines>
Claims: <each factual claim with how it was verified; "unverified" is allowed and honest>
Risks: <anything you are unsure about>
Memory candidates: <facts worth retaining, one line each, or "none">
Retained: deferred - <n> candidates   |   Retained: none - <reason>
```
Never say "should work": a check ran and is quoted, or the claim is unverified.
A verifier that specifies a fix returns it as a Task Card the coordinator can
route: `TASK <id>: <one line>` / `Scope:` / `Design:` / `Done when:` / `Do not:`.

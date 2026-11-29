# Changes outside the repo: an audit log, not a gate (orchestration-ladder; read when a command touches anything outside the repo, or to read the audit tiers)

`scripts/irreversible.py` classifies each shell command during a run with no
model, and the PreToolUse hook records the result in `run.json`:

| Tier | Examples | What happens |
|---|---|---|
| mundane | emulator or dev/staging targets, deploys, index builds, dry runs | runs, logged |
| risky | `firestore:delete`, imports, destructive SQL, backfills on production | runs, logged `review: pending` |
| never | the former never-list: merge PRs, push or force-push the base branch, delete a project/database/repo/backups, weaken protection | runs, logged `review: pending`, named first in the report |
| secret | a command whose output would print a secret value, or that carries one on its command line (`NAME_API_KEY=sk-...`) | **denied** - the one denial left; use `with_secrets.py`. The value is never stored: the audit log redacts it |

There is no intake policy and no approve step. `irreversible.py pending`
prints the `review: pending` rows as a checklist; `pr_checkpoint.py finish`
puts the same list in the PR body. No undo scripts, no rehearsals.

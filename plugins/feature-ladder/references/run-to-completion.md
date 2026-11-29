# Run to completion

(Read at the first critical decision, outside-repo command or secret.)

The user answered every question at intake. Never stop to ask.
- **Non-critical choice**: decide, note under "Assumptions", continue.
- **Critical decision** (costly to reverse, could go either way): take the
  recommended option, then
  `python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/pr_checkpoint.py checkpoint --title "<question>" --body-file <file>`
  (the question, options, what you assumed and why, how to switch); continue
  on the branch it switched to. Only between tasks.
- **Outside the repo** (deploys, index builds, data steps, merges): run what
  the feature needs, when it needs it. The audit hook records every such
  command in run.json, with `review: pending` when it touched production or
  was on the former never-list; nothing waits for a verdict and there is no
  approve step. Before a command the hook would label risky or never, ask
  `confidence.py action --action "<command>"`: `reshard` means run its
  preview or dry-run form first when the tool has one, then the real
  command, and record both. No undo scripts, no rehearsals.
- **Secrets**: names go on the card as `Secrets: NAME -> ENV_VAR`; workers use
  `with_secrets.py`; values never appear anywhere.
- Not a git repo: skip the branch scripts, apply the same rules by hand.

# Branch (step 4 of commands/feature.md; read when `pr_checkpoint.py start` exits 1)

Exit 2 means the folder is not a git repo: continue without branches. Mention
`pr_disabled_reason` in one line if PRs are off. Exit 1 with "a run is
active" means an earlier run in this repository was never finished: tell the
user, and start again only after they choose `pr_checkpoint.py finish` or
`pr_checkpoint.py abort` for it. Relay any `warnings` line (for example that
HEAD was moved back to the base branch of the previous run).

# Acceptance without a model (orchestration-ladder; read when you run verify.py by hand)

```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/verify.py run --id <task-id> \
    --check "<done-when command>" [--check ...] --scope <path> [--scope ...] \
    --changed <file the packet says it changed> [--changed ...] [--base <ref>] \
    [--timeout S] [--total-timeout S]
```

It runs each command as written, records exit code and output tail, and flags
files outside Scope or a wrong `Changed:` claim (exit 0 green, 1 a check
failed or would print a secret, 2 scope or claim mismatch). On Windows the
checks run in Git Bash when it is installed, the shell the worker wrote them
in. `--timeout` bounds one check and `--total-timeout` the whole run (it
fits one 10-minute tool call by default); at the limit the command and
everything it started are stopped. FEATURE-REPORT.md and DESIGN.md at the
repo root are ignored unless the card's Scope or `Changed:` names them. Exit 1:
re-dispatch once, then one band up once, then `partial`.

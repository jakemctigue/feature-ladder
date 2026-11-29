# Many OpenRouter agents at once (OpenClaude)

(Read when two or more cards go to an OpenRouter runner with disjoint Scopes.)

When two or more cards go to an OpenRouter runner (the GLM tier, Inkling) and
their Scopes do not overlap, you may run them at the same time instead of
putting them in the `run_cards.py` plan (which runs cards one after another):
```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/openclaude_runner.py fanout --card .feature-ladder/cards/T1.md --id T1 --rung implementer --card .feature-ladder/cards/T2.md --id T2 --rung mechanic
```
Each card runs on its own OpenClaude agent (the `oc` CLI) on its rung's
OpenRouter model, at the same time, after one session budget slot each. Add
`--model <id>` after a card to put it on another OpenRouter model; cost is not
the limit, the budget is. The packets come back in the order given. Exit 0
every packet; 1 a card failed (its packet is `partial`); 4 a card was refused
by the budget (final); 3 OpenClaude is not installed or OpenRouter refused the
key: run each card with its printed runner, or on its Claude rung. Background
it as you would an external worker (the GLM 5.3 orchestrator runs it in the
foreground). A single card stays in the plan. After a fan-out, verify yourself: one
`verify.py run` with every card's `--check`, `--scope` and `--changed` together
(they share the checkout), and `--base` = `base_sha` from run.json.

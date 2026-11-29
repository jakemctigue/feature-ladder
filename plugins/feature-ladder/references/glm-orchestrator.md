# Without the Agent tool (the GLM 5.3 orchestrator)

(Read this first when you run on GLM 5.3 through `external_coordinator.py`.)

When you run on GLM 5.3 you have no Agent tool: a subagent started from an
OpenRouter session would bill OpenRouter at API prices. Everything else in
the loop is the same. Where the loop says `Agent(...)`, write the prompt (the
Task Card, or the integrator's or design step's prompt) to
`.feature-ladder/cards/<id>.md` and run, in the foreground:
```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/external_coordinator.py dispatch --card .feature-ladder/cards/<id>.md --id <id> --agent <agent> --model <model> --effort <effort>
```
It starts that agent on the user's own Claude sign-in (the Claude plan) with
its instructions, model and effort, after the same budget and spawn rules the
hook applies to an Agent call, and prints its Evidence Packet. Exit 0: the
packet. Exit 1: failed or timed out (a `partial` packet; treat it like a
failed check). Exit 3: it could not start (not signed in): close the card as
`partial` and say so in the report. Exit 4: refused by the budget or the spawn
rules; that is final, as a denied spawn is. `run_cards.py run --plan` (step 2b) and any external runner command you
run yourself also run in the foreground here: Bash allows 30 minutes in
this session, and a print-mode session is never woken by a background
notification. `run_cards.py` moves a card to its Claude rung itself on exit 3
from an external runner; for a runner command you ran yourself, dispatch the
same card with `external_coordinator.py dispatch` on its Claude rung instead.

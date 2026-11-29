# Researcher (read when `--researcher` is given; then continue with step 4 of commands/feature.md)

Switch effect, in full:

| Switch | Effect |
|---|---|
| `--researcher` | Show a short research brief first (what the feature wants from the codebase, a qualitative cost label per agent, what to expect), then continue the run from the same confirmed intake without re-asking. Uses no Opus and no Fable; see step 3b. |

## 3b. Researcher (only with `--researcher`)

```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/complexity-router/scripts/brief.py" find "<request text>"
```
If it prints a path, a brief for this exact request is saved: run
`brief.py show "<request text>"` and show it. Otherwise, only if the request
names an external library or API the repo does not already use, run ONE
evidence collector (T1: Inkling through OpenRouter; at most 8 bullets, saved
to `.feature-ladder/intake/<slug>-evidence.md`). Write its card to
`.feature-ladder/cards/<slug>-E1.md` (`TASK E1: <library or API>`, the
question: the current API surface the request needs, install or auth steps,
one pitfall, sources cited, no code changes) and run
```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/external_worker.py" run --card .feature-ladder/cards/<slug>-E1.md --id E1 --rung evidence-collector --timeout 540
```
Exit 3 (OpenRouter unavailable): dispatch `feature-ladder:evidence-collector`
(Haiku medium) with the same card instead. Then build the brief from the
confirmed intake:
```
python3 "${CLAUDE_PLUGIN_ROOT}/skills/complexity-router/scripts/brief.py" build --proposal .feature-ladder/intake/<slug>-proposal.json --intake .feature-ladder/intake/<slug>.json --switches researcher[,<other switches>] [--external "<name>" --evidence <file>]
```
It writes `.feature-ladder/intake/<slug>-brief.md` and prints it; show it,
followed by one `What memory says` line: the `memory` line of
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/hindsight-memory/scripts/recall.py" --query "<request text>" --paths <candidate files> --reuse .feature-ladder/intake/<slug>-recall.json --out .feature-ladder/intake/<slug>-recall.json`
(no model; it reuses the scout's recall). Then continue to step 4 in the same turn: the intake is already confirmed, so do not
ask anything again.

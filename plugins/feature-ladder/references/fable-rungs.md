# Fable rungs and per-feature reviews (read when `--second-opinion`, `--escalate`, `--ultra`, `--codex` or `--adversarial` is given)

| Switch | Effect |
|---|---|
| `--second-opinion` | Allows the Fable `second-opinion` rung for one sharp question the coordinator cannot settle. |
| `--escalate` | Allows `deep-verifier` (Fable high) and `architect-escalation` (Fable xhigh) for a bug the workers cannot isolate. |
| `--ultra` | Also allows the ultra-investigator (Fable max). Implies `--escalate`. |

`--codex` and `--adversarial` no longer run per feature: if given, say in one
line that reviews run once at the end of the session with
`/feature-ladder:wrap --review [--adversarial]`, and continue without them.

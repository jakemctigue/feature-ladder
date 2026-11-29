# What a feature run never does (read before any spawn the loop does not name)

Never in a feature run: Codex or adversarial review, `codex-reviewer`,
`second-opinion`, `deep-verifier`, `architect-escalation` and
`ultra-investigator` (unless your prompt lists their switch as ENABLED),
a memory agent (memory is written by `memory_gate.py flush` at
`/feature-ladder:wrap`), a check-runner mechanic, an Explore agent, Hindsight
`retain`. The one Fable rung a run reaches on its own is the `integrator`,
and only in step 4. A spawn hook enforces this and the session's subagent
budget: a denied spawn is final, so finish with what you have.

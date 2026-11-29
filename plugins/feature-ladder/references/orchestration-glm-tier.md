# The GLM tier (OpenRouter) (orchestration-ladder; read when a card's route has provider glm, inkling or --no-bs, or OpenClaude fans cards out)

Cards whose route has `provider: glm` (every mechanic card; implementer at
medium effort with score <= 6) run on GLM 5.3 Flash
(`z-ai/glm-5.3-flash:nitro`) through `scripts/external_worker.py`: a child
`claude -p` pointed at OpenRouter, the worker contract as its system prompt,
the same tools and audit hook, billed to OpenRouter credits instead of the
Claude plan. It is on by default (`workers: auto`) whenever the Claude CLI and
an OpenRouter key (env `OPENROUTER_API_KEY`, or the Secret Manager secret of
that name through gcloud) are present; otherwise `intake.py card` prints a
subagent runner and says why. `/feature-ladder:workers jev` switches the
cheap tier to `typesafe/jev-router`; `claude` turns it off. Configuration:
`~/.claude/feature-ladder/providers.json`.

Several OpenRouter cards whose Scopes do not overlap run together through
OpenClaude (`oc`, npm `@gitlawb/openclaude`), a Claude Code fork on any
OpenAI-compatible endpoint: `scripts/openclaude_runner.py fanout --card A --id
T1 --rung implementer --card B --id T2 --rung mechanic` starts one OpenClaude
agent per card at the same time, each on its rung's OpenRouter model (or
`--model`), one session budget slot each, and prints the packets in order.
`openclaude_runner.py team --prompt-file F --agents N` is one OpenClaude lead
(GLM 5.3) whose Agent tool starts up to N OpenRouter agents, held to N and to
the session budget by a PreToolUse hook (`gate`). Both bill OpenRouter only;
exit 3 when OpenClaude or the key is missing (run the cards one by one).

Cards with `provider: inkling` (T1, the evidence collector) run the same way
on Thinking Machines' Inkling family (the budget level picks which; Inkling 2 Small by default) with read-only
tools (`--rung evidence-collector`; web through WebFetch where offered, else
`curl`), and on Haiku medium when OpenRouter cannot take them. Silk has no T1
model, so under `--no-bs` they stay on Haiku.

**`--no-bs` (Silk Compute).** Only a run started with `--no-bs` (the switch
lands in `run.json`) moves the cheap tier to Silk Compute
(`https://api.silkcompute.com`, key `SILK_API_KEY` from the environment, the
repo's `.env`, `~/.claude/feature-ladder/.env` or Secret Manager), and only to models capable of each tier:
mechanic -> DeepSeek V4.1 Flash 1017 Fast; implementer score <= 6 -> DeepSeek
V4.1 Flash 1017; implementer/medium score 7-14 (the intermediate band, which
`external_worker.takes` adds) -> Kimi K3.1 Pro. T3 and up stay on Claude
(`--rung implementer-high` has no Silk model: exit 3). A 429
`concurrent_request_limit` is account-wide, so it first waits (5, 10, 15 s, or
Retry-After up to 15 s) and retries the same model; a model still busy, or busy
with 503 `under_capacity` / 429 `rate_limited`, before doing any work hands the
card to its fallback once (Hy4, or GLM-5.3 Flash for the mechanic tier); both
busy is exit 3 and the card runs on its Claude rung. A model that already
answered (output tokens) is never retried. Cost is the approximate drop in
`GET /v1/balance` (cards share one balance; unknown if it was topped up).

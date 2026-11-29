# `--no-bs` (read when `--no-bs` is given, or by `/model-router:feature:nobs`)

Switch effect, in full:

| Switch | Effect |
|---|---|
| `--no-bs` | For this run only, mechanic cards (score 0-3) run on Silk Compute's DeepSeek V4.1 Flash 1017 Fast instead of OpenRouter. Silk is capped at the same tier as OpenRouter: every implementer card stays on Claude Sonnet, and evidence cards stay on Haiku. Needs `SILK_API_KEY` (environment, the repo's `.env`, `~/.claude/feature-ladder/.env`, or Secret Manager); without it the cards run on Claude and say why. Add `no-bs` to `switches` in step 3. |

## Per feature, in a session without hooks

When the user puts `--no-bs` on a feature request (or asks for that feature to
run "no-bs"), its mechanic cards run on Silk Compute's DeepSeek V4.1 Flash 1017
Fast instead of OpenRouter. Every implementer card stays on Claude Sonnet and
evidence cards stay on Haiku. Take the switch out of the request
text, add `"switches": ["no_bs"]` to the answers in the intake, and build each
of that feature's cards with
`python3 ${CLAUDE_PLUGIN_ROOT}/skills/complexity-router/scripts/intake.py card --no-bs '<task json>'`.
A session without hooks often has no `run.json`, so the flag is what carries
the switch: the route's `runner` names the Silk model and its `command`
already ends in `--no-bs`. Run that command as printed, exactly like a GLM
card (`runner.kind` decides; a card whose `provider` says `claude` is always a
subagent). A model that is busy before doing any work hands the
card to its fallback once (GLM-5.3 Flash). Exit 3
(no key, or the model and its fallback both busy): start the routed Claude
subagent instead. The key is `SILK_API_KEY` from the environment, the repo's
`.env` (git-ignored), `~/.claude/feature-ladder/.env` or Google Secret
Manager; without one the runner is `subagent` and its `note` says why. The
switch lasts for that feature only: leave `--no-bs` off the next feature's
cards unless the user asks again, and never set `FEATURE_LADDER_NO_BS` for the
session or put Silk in `providers.json` (a `"silk"` block there may only change
a tier's model).
`python3 ${CLAUDE_PLUGIN_ROOT}/skills/orchestration-ladder/scripts/external_worker.py check --no-bs --probe`
shows the Silk setup, the balance and each model's probe. Cost per card is the
approximate drop in the Silk balance.

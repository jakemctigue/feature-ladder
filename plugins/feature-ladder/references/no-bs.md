# `--no-bs` (read when `--no-bs` is given, or by `/feature-ladder:feature:nobs`)

Switch effect, in full:

| Switch | Effect |
|---|---|
| `--no-bs` | For this run only, the cheap tier runs on Silk Compute's open-weight models, each on the tier it is capable of: DeepSeek V4.1 Flash 1017 Fast for mechanic cards, DeepSeek V4.1 Flash 1017 for small implementer cards (score <= 6), Kimi K3.1 Pro for the intermediate band (implementer/medium, score 7-14). T3 and up stay on Claude. Needs `SILK_API_KEY` (environment, the repo's `.env`, `~/.claude/feature-ladder/.env`, or Secret Manager); without it the cards run on Claude and say why. Add `no-bs` to `switches` in step 3. |

## Per feature, in a session without hooks

When the user puts `--no-bs` on a feature request (or asks for that feature to
run "no-bs"), its cheap tier runs on Silk Compute's open-weight models instead
of OpenRouter, each on the tier it is capable of: mechanic cards on DeepSeek
V4.1 Flash 1017 Fast, implementer cards up to score 6 on DeepSeek V4.1 Flash
1017, and implementer/medium cards scoring 7-14 (Sonnet medium otherwise) on
Kimi K3.1 Pro. T3 and up stay on Claude. Take the switch out of the request
text, add `"switches": ["no_bs"]` to the answers in the intake, and build each
of that feature's cards with
`python3 ${CLAUDE_PLUGIN_ROOT}/skills/complexity-router/scripts/intake.py card --no-bs '<task json>'`.
A session without hooks often has no `run.json`, so the flag is what carries
the switch: the route's `runner` names the Silk model and its `command`
already ends in `--no-bs`. Run that command as printed, exactly like a GLM
card, also for a 7-14 card whose `provider` still says `claude`
(`runner.kind` decides). A model that is busy before doing any work hands the
card to its fallback once (Hy4, or GLM-5.3 Flash for mechanic cards). Exit 3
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

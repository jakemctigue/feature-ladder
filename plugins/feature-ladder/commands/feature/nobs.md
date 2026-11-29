---
description: "The same feature run as /model-router:feature with mechanic cards on Silk Compute (an open-weight model, for this run only; needs SILK_API_KEY, otherwise the cards run on Claude and say why; implementer cards always stay on Claude). Usage - /model-router:feature:nobs <description> [--auto] [--no-merge] [--orchestrator glm|fable|opus] [--researcher]"
argument-hint: <feature description> [--auto] [--no-merge] [--orchestrator glm|fable|opus] [--researcher]
---

Treat `$ARGUMENTS` as the feature request with the `--no-bs` switch set.

Read `${CLAUDE_PLUGIN_ROOT}/references/no-bs.md`, then follow
`${CLAUDE_PLUGIN_ROOT}/commands/feature.md` from its first step with that
request and the switch.

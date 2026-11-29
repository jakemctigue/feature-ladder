---
description: "The same feature run as /feature-ladder:feature with the cheap tier on Silk Compute (open-weight models, for this run only; needs SILK_API_KEY, otherwise the cards run on Claude and say why). Usage - /feature-ladder:feature:nobs <description> [--auto] [--no-merge] [--orchestrator glm|fable|opus] [--researcher]"
argument-hint: <feature description> [--auto] [--no-merge] [--orchestrator glm|fable|opus] [--researcher]
---

Treat `$ARGUMENTS` as the feature request with the `--no-bs` switch set.

Read `${CLAUDE_PLUGIN_ROOT}/references/no-bs.md`, then follow
`${CLAUDE_PLUGIN_ROOT}/commands/feature.md` from its first step with that
request and the switch.

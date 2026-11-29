---
description: "Settle every application and architecture detail of a whole app first, with as many questions as it takes, store the architecture in Hindsight, then build it feature by feature (one atomic ladder run each). Usage - /feature-ladder:brainstorm <description> [--auto] [--no-merge] [--orchestrator glm|fable|opus] | /feature-ladder:brainstorm --from [app-slug] [feature-id]"
argument-hint: <app description> [--auto] [--no-merge] [--orchestrator glm|fable|opus] | --from [app-slug] [feature-id]
---

Treat `$ARGUMENTS` as the request with the `--brainstorm` switch set (or
`--from-brainstorm` when the arguments start with `--from`).

Read `${CLAUDE_PLUGIN_ROOT}/references/brainstorm.md` and follow it. It hands
each feature to `${CLAUDE_PLUGIN_ROOT}/commands/feature.md`.

---
name: model-ladder-router
description: Retired. This standalone skill is replaced by the feature-ladder plugin, which serves Claude Code and the Claude desktop app. Install the plugin from this repository and use /model-router:feature, /model-router:feature:nobs, /model-router:brainstorm or /model-router:research.
---

# Model ladder router (retired)

This standalone skill is retired. Its rules now live in the feature-ladder
plugin, which serves both Claude Code and the Claude desktop app, so there is
one copy to keep current.

Install the plugin from this repository (`plugins/feature-ladder`) and use:

- `/model-router:feature <request>` - one atomic feature
- `/model-router:feature:nobs <request>` - the same run with the cheap tier on Silk Compute
- `/model-router:brainstorm <app>` - settle a whole app first, then build it feature by feature
- `/model-router:research <request>` - research a feature without building it

A session without the plugin's hooks (for example the desktop app) reads
`references/no-hooks.md` in the plugin: it charges the session budget before
every spawn, flushes memory after each feature and writes the end-of-session
summary by hand.

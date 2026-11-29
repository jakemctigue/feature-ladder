---
name: model-ladder-router
description: Claude app counterpart of the model-router plugin (feature-ladder). Deterministically pick the model, effort and skills for each coding or research task before delegating it to subagents, by fetching the plugin's own prompts and scripts and following them. Use when splitting work across subagents or when asked which model or skills a task needs.
---

# Model ladder router (the model-router plugin, in the Claude app)

This skill holds no procedure of its own. It fetches the model-router plugin
at one pinned release, follows the plugin's prompt files, and applies one
short list of differences for a session with no plugin, no hooks and no plugin
subagent types. The plugin and this skill therefore cannot drift apart.

## Hard rules (they apply before anything is read)

- Never route, or pick a worker's model, effort or skills, by judgment: only
  the plugin's scripts decide. Same facts in, same answer out.
- Never start a Fable subagent, except the integrator after two or more coding
  agents wrote code for one feature, or when the user asks for one by name.
- Never print a secret value.
- The session budget is a hard stop: charge it before every subagent, and on
  exit 4 do not start the subagent.

## Sub-commands

The first word after the skill name picks the flow; the rest is the request
(`$ARGUMENTS` in the plugin's files).

| Say | Flow |
|---|---|
| `feature <request>` (the default when no sub-command is given) | one atomic feature |
| `feature:nobs <request>` | the same run with the cheap tier on Silk Compute |
| `brainstorm <request>`, `brainstorm --from [app-slug] [feature-id]` | settle a whole app first, then build it feature by feature |
| `research <question>` | research a feature without building it |
| `route` | dry-run the router on a task |
| `scope` | scope a request without building it |
| `skills` | show the skills the selector picks for a task |
| `workers` | show the workers and where each would run |
| `recall` | read what memory holds for a task |
| `wrap` | end-of-session memory, summary and review |
| `codex-review` | the Codex review of the session's diff |

The older switches `--brainstorm`, `--from-brainstorm` and `--no-bs` still
work on `feature`.

## 1. Fetch the plugin (once per conversation)

If `.feature-ladder/v1.24.0/` does not exist in the working folder, run:

```bash
mkdir -p .feature-ladder/v1.24.0 && curl -fsSL https://github.com/jakemctigue/feature-ladder/archive/refs/tags/v1.24.0.tar.gz | tar -xz --strip-components=3 -C .feature-ladder/v1.24.0 feature-ladder-1.24.0/plugins/feature-ladder
```

That unpacks only the plugin folder, so `.feature-ladder/v1.24.0/` holds
`commands/`, `agents/`, `references/`, `skills/` and `hooks/`. Then check it:

```bash
python3 .feature-ladder/v1.24.0/skills/complexity-router/scripts/route.py --table >/dev/null && echo FETCH_OK
```

(Use `python` wherever `python3` is missing.) If that does not print
`FETCH_OK`, fall back to a clone and use `.feature-ladder/repo/plugins/feature-ladder`
as the root:

```bash
git clone --depth 1 --branch v1.24.0 https://github.com/jakemctigue/feature-ladder .feature-ladder/repo
```

If both fail, say the scripts could not be downloaded and stop. Never route by
judgment. Never edit the downloaded files. Then, once:

```bash
python3 <root>/skills/orchestration-ladder/scripts/session_budget.py new
```

## 2. Follow the plugin

Let ROOT be the folder from step 1 (`.feature-ladder/v1.24.0`, or the clone's
`plugins/feature-ladder`). Wherever a plugin file says `${CLAUDE_PLUGIN_ROOT}`,
read ROOT.

1. Read this skill's `references/app-differences.md` (next to this file) and
   apply it throughout.
2. Read `ROOT/commands/<sub-command>.md` (`feature:nobs` is
   `ROOT/commands/feature/nobs.md`) and follow it, with the request as its
   `$ARGUMENTS`.
3. Read plugin reference files only when the file you are following tells you
   to.

Where the plugin file and `app-differences.md` disagree about how to run
something in this app, `app-differences.md` wins; everything else, the plugin
file wins.

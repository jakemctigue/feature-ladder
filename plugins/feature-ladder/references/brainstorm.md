# Brainstorm flow (read for `--brainstorm`, `--from-brainstorm` or `/model-router:brainstorm`)

Switch effects, in full:

| Switch | Effect |
|---|---|
| `--brainstorm` | Before any feature is scoped: settle every application and architecture detail of the whole app, asking as many questions as it takes (a first round, then follow-up rounds while details are open), store the architecture in Hindsight, split the app into features, then offer to pass it to the implementer: every feature now (one atomic run each), the first only, or not now (later with `--from-brainstorm`) (step 0b). The scout does it; no Opus, no Fable, no extra agent. |
| `--from-brainstorm [app-slug] [feature-id]` | Build from a concluded brainstorm: no request text, no questions. Takes the confirmed app sheet (the latest in this repo, or the one whose slug is given) and runs its queue from step 0b.5; with a feature id, just that feature. A plan-only sheet is built now. |

## 0b. Brainstorm (only with `--brainstorm` or `--from-brainstorm`)

The request is a whole app or a large piece of one. Everything about it is
gathered here, at the very front, with as many questions as it takes; only
then is it narrowed into features and built. `B` below is
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/complexity-router/scripts/brainstorm.py"`.
With `--from-brainstorm`, go straight to 6.

1. **Reuse.** `B find "<request text>"`. If it prints a path, the app sheet
   for this exact request was confirmed earlier: say "Reusing the app sheet
   you confirmed at <time>" in one line; if its `handoff.question` is set,
   ask it as in the end of 5, otherwise go to 6.
2. **Gather.** Dispatch the scout in brainstorm mode. It scans the repo,
   recalls what memory already settled, settles every detail (purpose,
   users, workflows, data model, permissions, integrations; platform, stack,
   data store, sign-in, hosting, secrets, testing and the rest, plus any
   detail this app needs that the sheet lacks), drafts the feature list and
   runs `B decide`:
   ```
   Agent(subagent_type="model-router:scoper", model="sonnet", effort="medium", name="app-brainstorm",
         prompt="Request: <request text>\nMode: brainstorm\nDecide mode: <auto | default>\nFollow your instructions exactly.")
   ```
3. **Ask** (skip with `--auto`). Show one line of counts (`counts`:
   details, settled without asking, asked). Then ask everything with
   AskUserQuestion, at most 4 questions per call, however many calls it
   takes, in this order: `decisions` (`orchestrator` and `session_agents`
   when present - skip `orchestrator` when `--orchestrator` was given), then every item of
   `questions` as given (`header`, `question`, options; the recommended
   option first), then `open_text` as one plain numbered message the user
   answers in their own words. There is no cap on questions.
   **Unconventional thinking is part of every brainstorm's questions.** The
   scout's guide (step 4b) already ran the `unconventional-thinking` pass, so
   an option labelled `Unconventional: ...` is that pass's alternative: ask it
   as given, last, never as the recommendation. `counts.unconventional` says
   how many questions carry one. When the `unconventional-thinking` skill is
   installed in this session, invoke it once (Skill tool) on the architecture
   questions that carry none before you ask: where it finds a real structural
   alternative, add it to that question as one more option (label
   `Unconventional: <= 46 chars`, the source idea and its tradeoff in the
   description; four options at most, so it replaces the last one when there
   are four). If it finds none, ask the question as it is. Never drop or
   reorder the scout's options to make room for more than one.
4. **Confirm.** Write `{"answers": {"<detail>": "<the chosen label, or the user's words>"}, "decisions": {"<id>": "<chosen label>"}}`
   (with `--auto` and no session budget yet: `"decisions": {"session_agents": "Small"}`)
   to `.feature-ladder/brainstorm/<slug>-answers.json` and run
   `B apply <the sheet path the scout returned> .feature-ladder/brainstorm/<slug>-answers.json`.
   It writes the confirmed app sheet (`written_to`; `readable`: a `.md` to
   point the user at) and queues the features in build order.
5. **Follow up until the app is defined.** While `next_step` is `revise`
   (it names why under `revise_because`: details still open, details the
   answers newly call for, features to rewrite):
   - dispatch the same scout with `Mode: brainstorm revise\nApp sheet: <written_to>`
     and nothing else. It proposes the open and newly needed details and
     runs `B followup` (which prints this round's questions), and rewrites
     the features with `B features`;
   - if `B followup` printed questions or `open_text` (and not `--auto`),
     ask them exactly as in 3, write `{"answers": {...}}` to
     `.feature-ladder/brainstorm/<slug>-followup-answers.json` and run
     `B refine <written_to> <that file>`; with `--auto` run
     `B refine <written_to>` (the proposals stand);
   - look at `next_step` again (from `refine`, or from `features` when
     nothing was asked).
   Every round happens before anything is built; after `MAX_ROUNDS` (3)
   follow-up rounds `followup` asks nothing more and the scout's proposals
   stand. Then store the architecture: `B remember` (no model; one
   `[decision] \`arch:<detail>\` ...` fact per settled architecture detail,
   written to Hindsight in the background, outside the per-session cap,
   before the first feature runs). Tell the user in one short message: the
   sheet's path, the features in order (one line each), what was dropped,
   and how many architecture facts went to memory.
   **Pass it to the implementer.** Ask `handoff.question` (the sheet's last
   output) with AskUserQuestion: implement every feature now, the first
   only, or not now. With `--auto`, take the first option. Then go to 6 with
   `--build <the chosen option's value: all | first | plan>` - exactly the
   `--from-brainstorm` hand-off. For `plan` (not now), run
   `B next --build plan`, say "Build it later with `<handoff.command>`" and
   stop.
6. **Build from the queue.** `B next --build <the hand-off answer>` returns
   the next feature (with `--from-brainstorm`:
   `B next --build <first when a feature id was given, else all> [--app <app-slug>] [--feature <feature-id>]`;
   if it names no sheet, say "No concluded brainstorm here: run
   `/model-router:feature <the app> --brainstorm` first" and stop). Relay
   any `warning`. While `feature` is not null:
   - run steps 1 to 5 of `commands/feature.md` for `feature.request` exactly as for a single
     feature, in `--auto` mode (nothing is asked again; the session answers
     are already stored), adding `"brainstorm": <feature.brainstorm>` to the
     answers file in its step 3 and `App context: <feature.brainstorm.context>`
     to the scout's prompt in its step 1;
   - then `B done <feature.id> --status <done | partial>` from the
     coordinator's report;
   - stop after this one when `build` is `first` or `--no-merge` was given
     (later features need the earlier ones merged); otherwise `B next` again
     (without `--feature`).
   When `feature` is null, relay its `note` (finished, blocked, plan only, or
   the session budget is spent) with `remaining`, and add: "Continue with
   `<handoff.command from the sheet>`" (`/model-router:feature --from-brainstorm <slug>`).

Without `--brainstorm` or `--from-brainstorm` none of this runs, and the
scout never loads its brainstorm instructions (`B guide`).

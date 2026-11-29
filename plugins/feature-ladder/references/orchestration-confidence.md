# The confidence surface (what the gates became) (orchestration-ladder; read when you run or explain confidence.py)

Before each Task Card, and as advice before a risky command, the coordinator
runs `scripts/confidence.py`. It turns the feature's one Hindsight recall into
an emotionally textured surface: every remembered fact is scored for
sentiment (a pitfall reads as a warning, a convention or a test strategy as
steady ground; a lexicon by default, Jev through OpenRouter with
`--scorer jev`), weighted by how closely it touches the files and commands at
hand, and folded with the card's size (or the command's tier) and the
evidence so far into one number in [0, 1], with a mood: `unknown`, `wary`,
`steady`, `confident`.

| Confidence | Card | Command |
|---|---|---|
| >= 0.60 | proceed | run it |
| < 0.60 | **reshard**: split into smaller cards by independent file sets, recall again per shard; once per feature | run the preview or dry-run form first when the tool has one, then the real command |

It never blocks anything. The number, the decision and the mood go on the
card's `Confidence:` line and into FEATURE-REPORT.md. The threshold is
`FEATURE_LADDER_CONFIDENCE_THRESHOLD` (default 0.60).

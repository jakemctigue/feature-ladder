# `--orchestrator` (read when `--orchestrator glm|fable|opus` is given)

| Switch | Effect |
|---|---|
| `--orchestrator glm\|fable\|opus` | The model that runs the coordinator for this run: Opus 5.5 at xhigh effort (the default when nothing is picked), GLM 5.3 (the full model, through OpenRouter, billed to OpenRouter credits; only when asked for), or Fable 5.2. Answers the up-front orchestrator question in advance, so it is not asked. |

In step 3, add `"orchestrator": "<glm|fable|opus>"` at the top level of the answers file.

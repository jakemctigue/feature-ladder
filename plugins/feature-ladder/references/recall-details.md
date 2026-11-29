# Recall details (step 1 of agents/coordinator.md; read on `mcp_fallback` or before a reshard)

If it prints `mcp_fallback`, make that one Hindsight MCP
`recall`, save the result to `recall.json` and run `recall.py --from
.feature-ladder/runs/<slug>/recall.json` with the same `--query` and
`--paths`.

For a reshard, run it once per shard with that shard's title
and files and `--reuse .feature-ladder/runs/<slug>/recall.json` (no second
network call).

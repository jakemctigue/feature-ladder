# Reshard (step 2 of agents/coordinator.md; read when `confidence.py card` exits 5)

Exit 5 is `reshard`: split the card into the number of shards it names, by
independent file sets, one concern each (at most `budget.workers` + 1
cards; sequential when the budget allows one worker), and run
`confidence.py card` once more per shard with the same recall. One
reshard per feature; after that proceed and record the number.

# S10 · Live results: pass^k, cost and latency

Primary `not-a-real-model`, fallback `openai/gpt-oss-20b`, k = 1 runs per task, 2026-11-30. Raw runs: `docs/evidence/s10_measurements.jsonl`.

pass^k = 1 only if all k runs pass (outcome check and trajectory check).

| Task | Runs | Outcome ok | Trajectory ok | pass^k | Fallback used | Mean tokens | Mean cost (USD) | Mean latency (s) | Max latency (s) |
|---|---|---|---|---|---|---|---|---|---|
| fan_lubrication | 1 | 0/1 | 0/1 | 0 | 1/1 | 778 | 0.000071 | 9.78 | 9.78 |

Overall pass^1: 0/1 tasks · total cost $0.000071 for 1 runs.

Must-not-act runs: 

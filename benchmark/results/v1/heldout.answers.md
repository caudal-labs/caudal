# Answering layer: heldout.answers

300 probes, context budget 6 turns (`full` has every turn). Right = the answer contains the gold value.

| strategy | avg turns | aside | drop | interleaved | return | single | stale | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| full | 24.3 | 0.62 | 0.50 | 0.40 | 0.44 | 0.58 | 0.34 | **0.48** (0.42–0.54) |
| last | 6.0 | 0.22 | 0.00 | 0.04 | 0.00 | 0.22 | 0.26 | **0.12** (0.09–0.16) |
| bm25 | 6.0 | 0.30 | 0.30 | 0.26 | 0.28 | 0.40 | 0.28 | **0.30** (0.25–0.36) |
| decayed+cue+drop | 5.6 | 0.36 | 0.46 | 0.22 | 0.22 | 0.44 | 0.38 | **0.35** (0.30–0.40) |
| caudal-user | 5.6 | 0.40 | 0.40 | 0.22 | 0.22 | 0.46 | 0.38 | **0.35** (0.30–0.40) |

- sessions: `data/heldout.extracted.jsonl`
- 1497 API calls (3 from cache), 569,222 input and 79,586 output tokens, about $1.93

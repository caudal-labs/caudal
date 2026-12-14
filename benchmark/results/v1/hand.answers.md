# Answering layer: hand.answers

5 probes, context budget 6 turns (`full` has every turn). Right = the answer contains the gold value.

| strategy | avg turns | aside | drop | interleaved | return | stale | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| full | 17.8 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | **0.00** (0.00–0.00) |
| last | 6.0 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | **0.00** (0.00–0.00) |
| bm25 | 6.0 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | **0.00** (0.00–0.00) |
| decayed+cue+drop | 4.8 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | **0.00** (0.00–0.00) |
| caudal-user | 4.8 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | **0.00** (0.00–0.00) |

- sessions: `data/hand.extracted.jsonl`
- 25 API calls (0 from cache), 7,634 input and 1,523 output tokens, about $0.03

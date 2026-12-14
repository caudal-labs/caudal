# Answering layer: hand.answers

5 probes, context budget 6 turns (`full` has every turn).

- **item**: Claude Sonnet 5.5 names the item the probe refers to (all probes).
- **value**: the answer contains the gold value (0 probes whose value the conversation states before the probe).

| strategy | avg turns | item: aside | item: drop | item: interleaved | item: return | item: stale | **item, all** (95% CI) | **value** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| full | 17.8 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | **1.00** (1.00–1.00) | |
| last | 6.0 | 1.00 | 0.00 | 0.00 | 0.00 | 1.00 | **0.40** (0.00–0.80) | |
| bm25 | 6.0 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | **0.80** (0.40–1.00) | |
| decayed+cue+drop | 4.8 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | **0.60** (0.20–1.00) | |
| caudal-user | 4.8 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | **0.60** (0.20–1.00) | |
| decayed+cue+drop+bm25 | 4.8 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | **0.60** (0.20–1.00) | |
| caudal-user+bm25 | 4.8 | 0.00 | 0.00 | 1.00 | 1.00 | 1.00 | **0.60** (0.20–1.00) | |

- sessions: `data/hand.extracted.jsonl`
- 2 API calls (33 from cache), 1,070 input and 95 output tokens, about $0.00

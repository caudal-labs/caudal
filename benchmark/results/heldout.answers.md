# Answering layer: heldout.answers

300 probes, context budget 6 turns (`full` has every turn).

- **item**: Claude Sonnet 5.5 names the item the probe refers to (all probes).
- **value**: the answer contains the gold value (144 probes whose value the conversation states before the probe).

| strategy | avg turns | item: aside | item: drop | item: interleaved | item: return | item: single | item: stale | **item, all** (95% CI) | **value** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| full | 24.3 | 1.00 | 0.96 | 0.98 | 1.00 | 1.00 | 1.00 | **0.99** (0.98–1.00) | **0.97** (0.94–0.99) |
| last | 6.0 | 0.98 | 0.00 | 0.00 | 0.00 | 1.00 | 1.00 | **0.50** (0.44–0.56) | **0.17** (0.11–0.24) |
| bm25 | 6.0 | 0.32 | 0.06 | 0.06 | 0.04 | 0.82 | 0.34 | **0.27** (0.22–0.33) | **0.67** (0.60–0.75) |
| decayed+cue+drop | 5.6 | 0.68 | 0.96 | 0.84 | 0.80 | 1.00 | 1.00 | **0.88** (0.84–0.91) | **0.62** (0.55–0.70) |
| caudal-user | 5.6 | 0.68 | 0.96 | 0.84 | 0.72 | 1.00 | 1.00 | **0.87** (0.83–0.90) | **0.62** (0.54–0.69) |
| decayed+cue+drop+bm25 | 5.6 | 0.56 | 0.82 | 0.48 | 0.48 | 1.00 | 1.00 | **0.72** (0.67–0.77) | **0.81** (0.74–0.87) |
| caudal-user+bm25 | 5.6 | 0.56 | 0.82 | 0.48 | 0.36 | 1.00 | 1.00 | **0.70** (0.65–0.75) | **0.81** (0.75–0.88) |

- sessions: `data/heldout.extracted.jsonl`
- 279 API calls (1821 from cache), 158,487 input and 16,152 output tokens, about $0.48

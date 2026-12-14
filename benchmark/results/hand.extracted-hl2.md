# Ranking layer: hand.extracted-hl2

5 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|
| caudal | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | **0.60** (0.20–1.00) |
| caudal-user | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | **0.60** (0.20–1.00) |
| decayed+cue+drop | 0.00 | 1.00 | 1.00 | 0.50 | 0.25 | **0.55** (0.20–0.90) |
| bm25+decayed | 0.00 | 1.00 | 1.00 | 0.00 | 0.25 | **0.45** (0.05–0.85) |
| bm25 | 0.25 | 0.20 | 1.00 | 0.00 | 0.25 | **0.34** (0.10–0.69) |
| frequency | 1.00 | 0.00 | 0.00 | 0.00 | 0.33 | **0.27** (0.00–0.67) |
| recency | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.20** (0.00–0.60) |
| decayed | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.20** (0.00–0.60) |
| caudal-focus | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.20** (0.00–0.60) |

## Mean reciprocal rank

| method | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|
| caudal-user | 0.50 | 1.00 | 1.00 | 1.00 | 0.33 | **0.77** |
| decayed+cue+drop | 0.50 | 1.00 | 1.00 | 0.75 | 0.52 | **0.75** |
| caudal | 0.33 | 1.00 | 1.00 | 1.00 | 0.33 | **0.73** |
| bm25+decayed | 0.50 | 1.00 | 1.00 | 0.50 | 0.52 | **0.70** |
| bm25 | 0.52 | 0.46 | 1.00 | 0.50 | 0.52 | **0.60** |
| frequency | 1.00 | 0.33 | 0.33 | 0.50 | 0.61 | **0.56** |
| decayed | 0.50 | 1.00 | 0.33 | 0.50 | 0.33 | **0.53** |
| recency | 0.50 | 1.00 | 0.33 | 0.33 | 0.33 | **0.50** |
| caudal-focus | 0.33 | 1.00 | 0.20 | 0.50 | 0.33 | **0.47** |

## Families

- **aside**: short aside on another topic, then 'it' refers back
- **stale**: long old topic, short new one; 'it' refers to the new one
- **return**: the probe names an older topic
- **interleaved**: two topics take turns; the probe names one
- **drop**: the user drops the newer topic

## Run

- sessions: `data/hand.extracted.jsonl`
- mentions: `extracted by Claude Haiku 5.5`
- decay-per-bucket: `0.1591 (half-life 2.0 min)`
- caudal: `http://localhost:18080`
- seconds: `0.4`

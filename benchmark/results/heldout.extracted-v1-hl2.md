# Ranking layer: heldout.extracted-hl2

300 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.96 | 0.72 | 0.98 | 0.36 | 0.75 | 0.04 | **0.63** (0.58–0.69) |
| caudal-user | 0.92 | 0.70 | 0.98 | 0.36 | 0.76 | 0.04 | **0.63** (0.57–0.68) |
| caudal | 0.78 | 0.72 | 0.86 | 0.36 | 0.76 | 0.02 | **0.58** (0.53–0.64) |
| decayed | 0.96 | 0.72 | 0.98 | 0.00 | 0.00 | 0.00 | **0.44** (0.39–0.50) |
| caudal-focus | 0.80 | 0.72 | 0.86 | 0.00 | 0.00 | 0.02 | **0.40** (0.35–0.46) |
| bm25+decayed | 0.52 | 0.32 | 0.42 | 0.23 | 0.34 | 0.24 | **0.34** (0.29–0.40) |
| frequency | 0.60 | 0.56 | 0.00 | 0.12 | 0.37 | 0.40 | **0.34** (0.30–0.39) |
| recency | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.33** (0.28–0.39) |
| bm25 | 0.33 | 0.28 | 0.21 | 0.28 | 0.31 | 0.26 | **0.28** (0.24–0.32) |

## Mean reciprocal rank

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.98 | 0.84 | 0.99 | 0.59 | 0.85 | 0.27 | **0.75** |
| caudal-user | 0.96 | 0.83 | 0.99 | 0.59 | 0.86 | 0.27 | **0.75** |
| caudal | 0.89 | 0.83 | 0.92 | 0.59 | 0.86 | 0.25 | **0.72** |
| decayed | 0.98 | 0.84 | 0.99 | 0.26 | 0.38 | 0.33 | **0.63** |
| bm25+decayed | 0.72 | 0.57 | 0.56 | 0.53 | 0.61 | 0.51 | **0.58** |
| caudal-focus | 0.90 | 0.83 | 0.92 | 0.21 | 0.30 | 0.24 | **0.57** |
| frequency | 0.78 | 0.74 | 0.25 | 0.41 | 0.57 | 0.62 | **0.56** |
| recency | 1.00 | 0.50 | 1.00 | 0.25 | 0.25 | 0.25 | **0.54** |
| bm25 | 0.61 | 0.55 | 0.40 | 0.58 | 0.59 | 0.51 | **0.54** |

## Families

- **single**: one topic; control where recency should win
- **aside**: short aside on another topic, then 'it' refers back
- **stale**: long old topic, short new one; 'it' refers to the new one
- **return**: the probe names an older topic
- **interleaved**: two topics take turns; the probe names one
- **drop**: the user drops the newer topic

## Run

- sessions: `data/heldout.extracted.jsonl`
- mentions: `extracted by Claude Haiku 5.5`
- decay-per-bucket: `0.1591 (half-life 2.0 min)`
- caudal: `http://localhost:18080`
- seconds: `31.4`

# Ranking layer: heldout.extracted-hl2

300 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.92 | 0.72 | 0.96 | 0.80 | 0.84 | 0.96 | **0.87** (0.83–0.90) |
| caudal-user | 0.92 | 0.70 | 0.92 | 0.76 | 0.84 | 0.96 | **0.85** (0.81–0.89) |
| caudal | 0.82 | 0.76 | 0.84 | 0.76 | 0.84 | 0.82 | **0.81** (0.76–0.85) |
| caudal-focus | 0.84 | 0.76 | 0.84 | 0.00 | 0.00 | 0.82 | **0.54** (0.49–0.60) |
| decayed | 0.94 | 0.72 | 0.96 | 0.00 | 0.00 | 0.00 | **0.44** (0.38–0.49) |
| bm25+decayed | 0.52 | 0.32 | 0.42 | 0.23 | 0.34 | 0.24 | **0.34** (0.29–0.40) |
| frequency | 0.60 | 0.56 | 0.00 | 0.12 | 0.37 | 0.35 | **0.33** (0.29–0.39) |
| recency | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.33** (0.28–0.39) |
| bm25 | 0.33 | 0.28 | 0.21 | 0.28 | 0.31 | 0.26 | **0.28** (0.24–0.32) |

## Mean reciprocal rank

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.96 | 0.84 | 0.98 | 0.90 | 0.92 | 0.98 | **0.93** |
| caudal-user | 0.96 | 0.83 | 0.96 | 0.88 | 0.92 | 0.98 | **0.92** |
| caudal | 0.90 | 0.86 | 0.91 | 0.88 | 0.92 | 0.88 | **0.89** |
| caudal-focus | 0.91 | 0.86 | 0.91 | 0.26 | 0.32 | 0.88 | **0.69** |
| decayed | 0.97 | 0.84 | 0.98 | 0.26 | 0.38 | 0.25 | **0.61** |
| bm25+decayed | 0.71 | 0.57 | 0.56 | 0.53 | 0.61 | 0.50 | **0.58** |
| frequency | 0.78 | 0.74 | 0.25 | 0.41 | 0.57 | 0.57 | **0.55** |
| bm25 | 0.61 | 0.55 | 0.40 | 0.58 | 0.59 | 0.50 | **0.54** |
| recency | 1.00 | 0.50 | 1.00 | 0.25 | 0.25 | 0.21 | **0.54** |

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
- seconds: `35.6`

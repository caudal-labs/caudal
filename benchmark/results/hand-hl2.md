# Ranking layer: hand-hl2

5 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|
| caudal | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | **0.80** (0.40–1.00) |
| caudal-user | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | **0.80** (0.40–1.00) |
| decayed+cue+drop | 0.00 | 1.00 | 1.00 | 0.50 | 1.00 | **0.70** (0.30–1.00) |
| bm25+decayed | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | **0.60** (0.20–1.00) |
| bm25 | 0.25 | 0.20 | 1.00 | 0.00 | 1.00 | **0.49** (0.14–0.85) |
| caudal-focus | 0.00 | 1.00 | 0.00 | 0.00 | 1.00 | **0.40** (0.00–0.80) |
| frequency | 1.00 | 0.00 | 0.00 | 0.00 | 0.33 | **0.27** (0.00–0.67) |
| recency | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.20** (0.00–0.60) |
| decayed | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.20** (0.00–0.60) |

## Mean reciprocal rank

| method | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|
| caudal | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | **0.90** |
| caudal-user | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | **0.90** |
| decayed+cue+drop | 0.50 | 1.00 | 1.00 | 0.75 | 1.00 | **0.85** |
| bm25+decayed | 0.50 | 1.00 | 1.00 | 0.50 | 1.00 | **0.80** |
| bm25 | 0.52 | 0.46 | 1.00 | 0.50 | 1.00 | **0.70** |
| caudal-focus | 0.50 | 1.00 | 0.33 | 0.50 | 1.00 | **0.67** |
| frequency | 1.00 | 0.33 | 0.33 | 0.50 | 0.61 | **0.56** |
| decayed | 0.50 | 1.00 | 0.33 | 0.50 | 0.33 | **0.53** |
| recency | 0.50 | 1.00 | 0.33 | 0.33 | 0.33 | **0.50** |

## Families

- **aside**: short aside on another topic, then 'it' refers back
- **stale**: long old topic, short new one; 'it' refers to the new one
- **return**: the probe names an older topic
- **interleaved**: two topics take turns; the probe names one
- **drop**: the user drops the newer topic

## Run

- sessions: `data/hand.jsonl`
- mentions: `oracle labels`
- decay-per-bucket: `0.1591 (half-life 2.0 min)`
- caudal: `http://localhost:18080`
- seconds: `0.4`

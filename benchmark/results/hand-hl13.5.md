# Ranking layer: hand-hl13.5

5 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|
| bm25+decayed | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | **0.80** (0.40–1.00) |
| caudal | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | **0.80** (0.40–1.00) |
| caudal-user | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | **0.80** (0.40–1.00) |
| decayed+cue+drop | 1.00 | 0.00 | 1.00 | 0.50 | 1.00 | **0.70** (0.30–1.00) |
| bm25 | 0.25 | 0.20 | 1.00 | 0.00 | 1.00 | **0.49** (0.14–0.85) |
| decayed | 1.00 | 0.00 | 0.00 | 0.00 | 1.00 | **0.40** (0.00–0.80) |
| caudal-focus | 1.00 | 0.00 | 0.00 | 0.00 | 1.00 | **0.40** (0.00–0.80) |
| frequency | 1.00 | 0.00 | 0.00 | 0.00 | 0.33 | **0.27** (0.00–0.67) |
| recency | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.20** (0.00–0.60) |

## Mean reciprocal rank

| method | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|
| bm25+decayed | 1.00 | 0.33 | 1.00 | 1.00 | 1.00 | **0.87** |
| caudal | 1.00 | 0.33 | 1.00 | 1.00 | 1.00 | **0.87** |
| caudal-user | 1.00 | 0.33 | 1.00 | 1.00 | 1.00 | **0.87** |
| decayed+cue+drop | 1.00 | 0.33 | 1.00 | 0.75 | 1.00 | **0.82** |
| bm25 | 0.52 | 0.46 | 1.00 | 0.50 | 1.00 | **0.70** |
| decayed | 1.00 | 0.33 | 0.33 | 0.50 | 1.00 | **0.63** |
| caudal-focus | 1.00 | 0.33 | 0.33 | 0.50 | 1.00 | **0.63** |
| frequency | 1.00 | 0.33 | 0.33 | 0.50 | 0.61 | **0.56** |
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
- decay-per-bucket: `0.02535 (half-life 13.5 min)`
- caudal: `http://localhost:18080`
- seconds: `0.4`

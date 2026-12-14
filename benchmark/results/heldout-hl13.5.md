# Ranking layer: heldout-hl13.5

300 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.80 | 0.68 | 0.02 | 0.62 | 0.74 | 0.68 | **0.59** (0.53–0.65) |
| caudal-user | 0.80 | 0.68 | 0.02 | 0.62 | 0.74 | 0.68 | **0.59** (0.53–0.65) |
| caudal | 0.72 | 0.62 | 0.02 | 0.62 | 0.74 | 0.60 | **0.55** (0.50–0.61) |
| caudal-focus | 0.72 | 0.62 | 0.02 | 0.10 | 0.32 | 0.60 | **0.40** (0.34–0.46) |
| decayed | 0.80 | 0.68 | 0.02 | 0.06 | 0.30 | 0.42 | **0.38** (0.33–0.44) |
| frequency | 0.60 | 0.56 | 0.00 | 0.12 | 0.37 | 0.41 | **0.34** (0.30–0.39) |
| bm25+decayed | 0.50 | 0.42 | 0.20 | 0.29 | 0.32 | 0.32 | **0.34** (0.29–0.39) |
| recency | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.33** (0.28–0.39) |
| bm25 | 0.33 | 0.28 | 0.21 | 0.28 | 0.31 | 0.26 | **0.28** (0.24–0.32) |

## Mean reciprocal rank

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.89 | 0.81 | 0.34 | 0.79 | 0.87 | 0.83 | **0.76** |
| caudal-user | 0.89 | 0.81 | 0.34 | 0.79 | 0.87 | 0.82 | **0.75** |
| caudal | 0.86 | 0.78 | 0.35 | 0.79 | 0.87 | 0.77 | **0.74** |
| caudal-focus | 0.86 | 0.78 | 0.35 | 0.36 | 0.54 | 0.77 | **0.61** |
| decayed | 0.89 | 0.81 | 0.34 | 0.37 | 0.56 | 0.65 | **0.60** |
| bm25+decayed | 0.70 | 0.63 | 0.43 | 0.57 | 0.59 | 0.56 | **0.58** |
| frequency | 0.78 | 0.74 | 0.25 | 0.41 | 0.57 | 0.63 | **0.56** |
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

- sessions: `data/heldout.jsonl`
- mentions: `oracle labels`
- decay-per-bucket: `0.02535 (half-life 13.5 min)`
- caudal: `http://localhost:18080`
- seconds: `29.1`

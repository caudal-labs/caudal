# Ranking layer: sweep-hl30

300 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.78 | 0.66 | 0.00 | 0.52 | 0.70 | 0.66 | **0.55** (0.50–0.61) |
| caudal | 0.68 | 0.76 | 0.00 | 0.52 | 0.70 | 0.66 | **0.55** (0.50–0.61) |
| caudal-user | 0.78 | 0.66 | 0.00 | 0.52 | 0.70 | 0.66 | **0.55** (0.50–0.61) |
| caudal-focus | 0.68 | 0.76 | 0.00 | 0.20 | 0.22 | 0.66 | **0.42** (0.37–0.48) |
| decayed | 0.78 | 0.66 | 0.00 | 0.14 | 0.24 | 0.48 | **0.38** (0.33–0.44) |
| bm25+decayed | 0.51 | 0.52 | 0.20 | 0.31 | 0.40 | 0.28 | **0.37** (0.32–0.42) |
| frequency | 0.64 | 0.51 | 0.00 | 0.19 | 0.28 | 0.44 | **0.34** (0.30–0.39) |
| recency | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.33** (0.28–0.39) |
| bm25 | 0.34 | 0.38 | 0.22 | 0.31 | 0.36 | 0.20 | **0.30** (0.26–0.35) |

## Mean reciprocal rank

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| caudal-user | 0.88 | 0.81 | 0.31 | 0.76 | 0.85 | 0.82 | **0.74** |
| decayed+cue+drop | 0.88 | 0.81 | 0.30 | 0.76 | 0.85 | 0.82 | **0.74** |
| caudal | 0.82 | 0.86 | 0.28 | 0.76 | 0.85 | 0.81 | **0.73** |
| caudal-focus | 0.82 | 0.86 | 0.28 | 0.44 | 0.49 | 0.81 | **0.62** |
| decayed | 0.88 | 0.81 | 0.30 | 0.43 | 0.52 | 0.69 | **0.61** |
| bm25+decayed | 0.72 | 0.71 | 0.42 | 0.58 | 0.64 | 0.52 | **0.60** |
| frequency | 0.80 | 0.73 | 0.25 | 0.44 | 0.52 | 0.64 | **0.56** |
| bm25 | 0.63 | 0.63 | 0.42 | 0.60 | 0.63 | 0.46 | **0.56** |
| recency | 1.00 | 0.50 | 1.00 | 0.25 | 0.25 | 0.25 | **0.54** |

## Families

- **single**: one topic; control where recency should win
- **aside**: short aside on another topic, then 'it' refers back
- **stale**: long old topic, short new one; 'it' refers to the new one
- **return**: the probe names an older topic
- **interleaved**: two topics take turns; the probe names one
- **drop**: the user drops the newer topic

## Run

- sessions: `/Users/fredy/projects/personal/caudal/benchmark/data/generated.jsonl`
- mentions: `oracle labels`
- decay-per-bucket: `0.01149 (half-life 30.0 min)`
- caudal: `http://localhost:18080`
- seconds: `29.9`

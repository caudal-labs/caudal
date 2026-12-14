# Ranking layer: sweep-hl2

300 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.90 | 0.62 | 0.98 | 0.76 | 0.84 | 0.90 | **0.83** (0.79–0.87) |
| caudal-user | 0.90 | 0.66 | 0.98 | 0.76 | 0.82 | 0.88 | **0.83** (0.79–0.87) |
| caudal | 0.80 | 0.76 | 0.94 | 0.76 | 0.82 | 0.76 | **0.81** (0.76–0.85) |
| caudal-focus | 0.80 | 0.76 | 0.94 | 0.00 | 0.00 | 0.76 | **0.54** (0.49–0.60) |
| decayed | 0.90 | 0.62 | 0.98 | 0.00 | 0.00 | 0.00 | **0.42** (0.36–0.47) |
| bm25+decayed | 0.53 | 0.44 | 0.42 | 0.37 | 0.42 | 0.20 | **0.40** (0.35–0.45) |
| frequency | 0.64 | 0.51 | 0.00 | 0.19 | 0.28 | 0.44 | **0.34** (0.30–0.39) |
| recency | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.33** (0.28–0.39) |
| bm25 | 0.34 | 0.38 | 0.22 | 0.31 | 0.36 | 0.20 | **0.30** (0.26–0.35) |

## Mean reciprocal rank

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.95 | 0.80 | 0.99 | 0.88 | 0.92 | 0.95 | **0.92** |
| caudal-user | 0.95 | 0.82 | 0.99 | 0.88 | 0.91 | 0.94 | **0.92** |
| caudal | 0.89 | 0.86 | 0.97 | 0.88 | 0.91 | 0.87 | **0.90** |
| caudal-focus | 0.89 | 0.86 | 0.97 | 0.25 | 0.29 | 0.87 | **0.69** |
| decayed | 0.95 | 0.80 | 0.99 | 0.26 | 0.36 | 0.33 | **0.62** |
| bm25+decayed | 0.73 | 0.67 | 0.56 | 0.61 | 0.65 | 0.47 | **0.62** |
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
- decay-per-bucket: `0.1591 (half-life 2.0 min)`
- caudal: `http://localhost:18080`
- seconds: `28.5`

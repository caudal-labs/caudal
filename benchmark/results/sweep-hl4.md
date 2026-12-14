# Ranking layer: sweep-hl4

300 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.86 | 0.84 | 0.58 | 0.56 | 0.80 | 0.78 | **0.74** (0.69–0.79) |
| caudal-user | 0.86 | 0.86 | 0.58 | 0.56 | 0.80 | 0.76 | **0.74** (0.69–0.79) |
| caudal | 0.74 | 0.78 | 0.54 | 0.56 | 0.80 | 0.70 | **0.69** (0.64–0.74) |
| caudal-focus | 0.74 | 0.78 | 0.54 | 0.00 | 0.02 | 0.70 | **0.46** (0.41–0.52) |
| bm25+decayed | 0.53 | 0.53 | 0.38 | 0.31 | 0.40 | 0.26 | **0.40** (0.35–0.45) |
| decayed | 0.86 | 0.84 | 0.58 | 0.00 | 0.04 | 0.04 | **0.39** (0.34–0.45) |
| frequency | 0.64 | 0.51 | 0.00 | 0.19 | 0.28 | 0.44 | **0.34** (0.30–0.39) |
| recency | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.33** (0.28–0.39) |
| bm25 | 0.34 | 0.38 | 0.22 | 0.31 | 0.36 | 0.20 | **0.30** (0.26–0.35) |

## Mean reciprocal rank

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.93 | 0.91 | 0.77 | 0.78 | 0.90 | 0.89 | **0.86** |
| caudal-user | 0.93 | 0.92 | 0.77 | 0.78 | 0.90 | 0.88 | **0.86** |
| caudal | 0.85 | 0.88 | 0.72 | 0.78 | 0.90 | 0.84 | **0.83** |
| caudal-focus | 0.85 | 0.88 | 0.72 | 0.28 | 0.35 | 0.84 | **0.65** |
| decayed | 0.93 | 0.91 | 0.77 | 0.30 | 0.42 | 0.42 | **0.63** |
| bm25+decayed | 0.73 | 0.72 | 0.54 | 0.57 | 0.64 | 0.50 | **0.62** |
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
- decay-per-bucket: `0.083 (half-life 4.0 min)`
- caudal: `http://localhost:18080`
- seconds: `29.7`

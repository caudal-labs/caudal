# Ranking layer: sweep-hl1

300 probes. A method is right when it ranks the item the probe refers to first.

## Accuracy@1

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 1.00 | 0.44 | 1.00 | 0.92 | 0.92 | 0.80 | **0.85** (0.81–0.89) |
| caudal-user | 1.00 | 0.44 | 1.00 | 0.84 | 0.88 | 0.80 | **0.83** (0.78–0.87) |
| caudal | 0.94 | 0.22 | 0.98 | 0.84 | 0.88 | 0.72 | **0.76** (0.71–0.81) |
| caudal-focus | 0.94 | 0.22 | 0.98 | 0.00 | 0.00 | 0.72 | **0.48** (0.42–0.53) |
| decayed | 1.00 | 0.44 | 1.00 | 0.00 | 0.00 | 0.00 | **0.41** (0.35–0.46) |
| bm25+decayed | 0.61 | 0.36 | 0.42 | 0.37 | 0.42 | 0.20 | **0.40** (0.35–0.45) |
| frequency | 0.64 | 0.51 | 0.00 | 0.19 | 0.28 | 0.44 | **0.34** (0.30–0.39) |
| recency | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.33** (0.28–0.39) |
| bm25 | 0.34 | 0.38 | 0.22 | 0.31 | 0.36 | 0.20 | **0.30** (0.26–0.35) |

## Mean reciprocal rank

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 1.00 | 0.72 | 1.00 | 0.96 | 0.96 | 0.90 | **0.92** |
| caudal-user | 1.00 | 0.72 | 1.00 | 0.92 | 0.94 | 0.90 | **0.91** |
| caudal | 0.97 | 0.61 | 0.99 | 0.92 | 0.94 | 0.86 | **0.88** |
| caudal-focus | 0.97 | 0.61 | 0.99 | 0.25 | 0.26 | 0.86 | **0.66** |
| bm25+decayed | 0.77 | 0.62 | 0.57 | 0.61 | 0.65 | 0.47 | **0.62** |
| decayed | 1.00 | 0.72 | 1.00 | 0.26 | 0.32 | 0.29 | **0.60** |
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
- decay-per-bucket: `0.29289 (half-life 1.0 min)`
- caudal: `http://localhost:18080`
- seconds: `29.1`

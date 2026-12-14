# Results

Ranking layer, with the oracle labels. The decay rate was chosen on the tuning set
(`data/generated.jsonl`, seed 7) and is reported on the held-out set
(`data/heldout.jsonl`, seed 8, 300 probes). Accuracy@1 is the share of probes where
the method ranks the gold item first. Brackets show a 95% bootstrap interval.

The LLM layers (extracted labels, answering) have not run yet.

## Summary

1. **The default decay rate is too slow for chat.** With the default half-life of
   13.5 minutes, Caudal ranks the gold item first for 0.55 of held-out probes. With a
   half-life of 2 minutes it reaches 0.81, and 0.86 when queried as below.
2. **Ask `/next` from the user's node, not `/focus`.** `/focus` adds up every edge
   that touches an item, so items that a turn lists or compares together score high.
   `/next?src=user:me` returns only the user's own edges. It scores 0.86 against 0.81
   at a 2-minute half-life.
3. **Used that way, Caudal matches the best hand-written heuristic, and does not beat
   it.** The heuristic `decayed+cue+drop` gets the same entity labels and scores
   0.88. Caudal never gets a probe right that the heuristic misses. The heuristic is
   right on 6 probes that Caudal misses, and all 6 come from the server's 30-second
   time buckets: with the same buckets, the heuristic also scores 0.86.
4. **No single decay rate handles both asides and topic switches.** A fast decay
   (1 minute) gets topic switches right and gets asides wrong; a slow one does the
   opposite. Two of the five hand-written sessions show the same split.
5. **Every simple baseline stays near 0.33.** Recency, frequency and keyword search
   each solve some families and fail the others.

On this task Caudal's value is not a better ranking. Its value is that a developer
does not have to write, store and serve the heuristic. The benchmark does not yet
test what a heuristic cannot do easily: paths across several hops, and memory shared
across sessions and agents.

## Held-out set, half-life 2 minutes

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.96 | 0.72 | 0.98 | 0.80 | 0.84 | 0.96 | **0.88** (0.84–0.91) |
| caudal-user | 0.96 | 0.70 | 0.96 | 0.72 | 0.84 | 0.96 | **0.86** (0.82–0.90) |
| caudal | 0.86 | 0.72 | 0.86 | 0.72 | 0.84 | 0.84 | **0.81** (0.76–0.85) |
| caudal-focus | 0.86 | 0.72 | 0.86 | 0.00 | 0.00 | 0.84 | **0.55** (0.49–0.61) |
| decayed | 0.96 | 0.72 | 0.98 | 0.00 | 0.00 | 0.00 | **0.44** (0.39–0.50) |
| bm25+decayed | 0.52 | 0.32 | 0.42 | 0.23 | 0.34 | 0.24 | **0.34** (0.29–0.40) |
| frequency | 0.60 | 0.56 | 0.00 | 0.12 | 0.37 | 0.41 | **0.34** (0.30–0.39) |
| recency | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.33** (0.28–0.39) |
| bm25 | 0.33 | 0.28 | 0.21 | 0.28 | 0.31 | 0.26 | **0.28** (0.24–0.32) |

## Held-out set, default half-life (13.5 minutes)

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.80 | 0.68 | 0.02 | 0.62 | 0.74 | 0.68 | **0.59** (0.53–0.65) |
| caudal-user | 0.80 | 0.68 | 0.02 | 0.62 | 0.74 | 0.68 | **0.59** (0.53–0.65) |
| caudal | 0.72 | 0.62 | 0.02 | 0.62 | 0.74 | 0.60 | **0.55** (0.50–0.61) |
| caudal-focus | 0.72 | 0.62 | 0.02 | 0.10 | 0.32 | 0.60 | **0.40** (0.34–0.46) |
| decayed | 0.80 | 0.68 | 0.02 | 0.06 | 0.30 | 0.42 | **0.38** (0.33–0.44) |

At this rate nothing solves `stale`: a topic the user switched to a few minutes ago
cannot outweigh ten minutes of older talk.

## Decay sweep on the tuning set

Accuracy@1 over all 300 probes:

| method | 1 min | 2 min | 4 min | 8 min | 13.5 min | 30 min |
|---|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.85 | 0.83 | 0.74 | 0.61 | 0.58 | 0.55 |
| caudal-user | 0.83 | 0.83 | 0.74 | 0.61 | 0.58 | 0.55 |
| caudal | 0.76 | 0.81 | 0.69 | 0.59 | 0.56 | 0.55 |
| caudal-focus | 0.48 | 0.54 | 0.46 | 0.42 | 0.41 | 0.42 |

`caudal` by family, which shows the trade-off between asides and topic switches:

| half-life | single | aside | stale | return | interleaved | drop |
|---|---:|---:|---:|---:|---:|---:|
| 1 min | 0.94 | 0.22 | 0.98 | 0.84 | 0.88 | 0.72 |
| 2 min | 0.80 | 0.76 | 0.94 | 0.76 | 0.82 | 0.76 |
| 4 min | 0.74 | 0.78 | 0.54 | 0.56 | 0.80 | 0.70 |
| 13.5 min | 0.68 | 0.76 | 0.04 | 0.52 | 0.70 | 0.66 |

2 minutes was chosen because it keeps every family at 0.76 or above. Full tables:
`results/sweep.md`.

## Hand-written sessions

Five probes, so these are examples, not statistics (`results/hand-hl*.md`):

"Right" means `caudal-user` and `decayed+cue+drop` both rank the gold item first.

| session | family | 2 min | 13.5 min |
|---|---|---|---|
| offsite: a refund question in the middle of picking a venue | aside | every decay method wrong | right |
| incident: a payment bug, a docs detour, then back | return | right | right |
| dinner: a long recipe talk, then a short wine choice | stale | right | every decay method wrong; only recency right |
| relocation: two job offers, then a dropped move | drop | right | right |
| schools: kindergartens and camps in turns | interleaved | Caudal right, heuristic tied (0.5) | Caudal right, heuristic tied (0.5) |

## What this means for Caudal

- Change the default decay for chat, or document a rate per use case. A 2-minute
  half-life with smaller time buckets (for example 5 seconds) fits chat sessions;
  the current default suits slower work.
- Document `/next?src=<user or session node>` as the way to ask what the user is on
  now, or give `/focus` an option that counts only edges from one node.
- Look at two-speed decay: keep a fast and a slow score, so an aside fades fast
  while the main thread stays.
- Pitch Caudal as the attention layer you do not have to build, not as a smarter
  ranker, until a benchmark shows a gain a heuristic cannot match. Candidates:
  multi-hop paths, and memory shared across sessions.

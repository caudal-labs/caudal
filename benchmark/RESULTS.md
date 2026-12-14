# Results

The decay rate was chosen on the tuning set (`data/generated.jsonl`, seed 7). Every
result below is on the held-out set (`data/heldout.jsonl`, seed 8, 300 probes)
unless it says otherwise. Accuracy@1 is the share of probes where the method ranks
the gold item first. Brackets show a 95% bootstrap interval.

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
6. **Labels written by Claude Haiku 5.5 work as well as hand-made ones**: 0.85
   against 0.86, once the labelling rules are explicit. With vaguer rules the first
   run scored 0.63, so the rules matter as much as the decay rate.
7. **In an agent, Caudal finds what the user means with a quarter of the context.**
   Choosing 6 turns with Caudal, Claude Sonnet 5.5 names the item the user means in
   0.87 of probes; with the last 6 turns, 0.50; with keyword search, 0.27; with all
   24 turns, 0.99.

On this task Caudal's value is not a better ranking. Its value is that a developer
does not have to write, store and serve the heuristic. The benchmark does not yet
test what a heuristic cannot do easily: paths across several hops, and memory shared
across sessions and agents.

## Answering layer

Each strategy picks the turns Claude Sonnet 5.5 sees, then Sonnet answers the probe
in JSON: which item the user means, and the answer. Labels come from Claude Haiku
5.5 (`data/heldout.extracted.jsonl`), and Caudal runs with a 2-minute half-life.

- **item**: Sonnet names the gold item, on all 300 probes.
- **value**: the answer contains the gold value, only on the 144 probes whose value
  the conversation states before the probe. In the other 156 nobody can know it.

| strategy | turns shown | single | aside | stale | return | interleaved | drop | **item** | **value** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| full | 24.3 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98 | 0.96 | **0.99** (0.98–1.00) | **0.97** (0.94–0.99) |
| decayed+cue+drop | 5.6 | 1.00 | 0.68 | 1.00 | 0.80 | 0.84 | 0.96 | **0.88** (0.84–0.91) | **0.62** (0.55–0.70) |
| caudal-user | 5.6 | 1.00 | 0.68 | 1.00 | 0.72 | 0.84 | 0.96 | **0.87** (0.83–0.90) | **0.62** (0.54–0.69) |
| decayed+cue+drop+bm25 | 5.6 | 1.00 | 0.56 | 1.00 | 0.48 | 0.48 | 0.82 | **0.72** (0.67–0.77) | **0.81** (0.74–0.87) |
| caudal-user+bm25 | 5.6 | 1.00 | 0.56 | 1.00 | 0.36 | 0.48 | 0.82 | **0.70** (0.65–0.75) | **0.81** (0.75–0.88) |
| last | 6.0 | 1.00 | 0.98 | 1.00 | 0.00 | 0.00 | 0.00 | **0.50** (0.44–0.56) | **0.17** (0.11–0.24) |
| bm25 | 6.0 | 0.82 | 0.32 | 0.34 | 0.04 | 0.06 | 0.06 | **0.27** (0.22–0.33) | **0.67** (0.60–0.75) |

How each ranked strategy picks turns: it keeps the last 2 turns, then adds turns that
mention the item it ranks first, most recent first. The `+bm25` versions add the
item's turns that best match the probe's words instead. That brings in the turn that
states the value (value 0.62 → 0.81), but often drops the turn where the user chose
the item, so Sonnet more often names another item (0.87 → 0.70). A context that keeps
both turns is the next thing to try.

## Extraction

Claude Haiku 5.5 reads each turn, the turn before it and the session's list of
entities, and returns the entities the turn refers to, any drops, and whether the user
states a decision. Agreement with the oracle labels on the held-out set:

| label | first prompt: precision / recall | final prompt: precision / recall |
|---|---|---|
| mentions | 0.98 / 0.99 | 0.98 / 0.98 |
| drops | 0.30 / 0.37 | 0.80 / 1.00 |
| decisions | 1.00 / 1.00 | 1.00 / 1.00 |
| cues | 0.97 / 1.00 | 0.97 / 1.00 |

The first prompt dropped only the topic in "forget the cars", not its items, and read
a change of subject as a drop. Ranking on those labels scored 0.63
(`results/heldout.extracted-v1-hl2.md`). The final prompt says both rules explicitly
and was checked on 30 tuning sessions before it ran on the held-out set. Ranking on
its labels, half-life 2 minutes:

| method | single | aside | stale | return | interleaved | drop | **all** (95% CI) |
|---|---:|---:|---:|---:|---:|---:|---:|
| decayed+cue+drop | 0.92 | 0.72 | 0.96 | 0.80 | 0.84 | 0.96 | **0.87** (0.83–0.90) |
| caudal-user | 0.92 | 0.70 | 0.92 | 0.76 | 0.84 | 0.96 | **0.85** (0.81–0.89) |
| caudal | 0.82 | 0.76 | 0.84 | 0.76 | 0.84 | 0.82 | **0.81** (0.76–0.85) |
| recency | 1.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | **0.33** (0.28–0.39) |

The LLM runs cost about $6.80 in total, including a first answering run whose test
was flawed (`results/v1/`: probes asked for values the chat never stated).

## Held-out set, half-life 2 minutes (oracle labels)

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

## Held-out set, default half-life (13.5 minutes, oracle labels)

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

- ~~Change the default decay for chat, or document a rate per use case.~~ Done:
  each space can have its own half-life (`PUT /spaces/{id}/settings`
  `{"halfLifeSeconds": 120}`), and `CAUDAL_HALF_LIFE` sets the server default in
  plain time. The README suggests a half-life per use case. The default stays at
  13.5 minutes, which suits coding sessions, the MCP server and the hooks. Rerun
  with the server at its default and each benchmark space set to 2 minutes:
  caudal-user 0.86 on the held-out set with oracle labels, 0.86 with extracted
  labels, as with the server-wide setting. Smaller time buckets are still open:
  changing the bucket size on a server with data would corrupt stored scores, so it
  needs a migration first.
- ~~Document `/next?src=<user or session node>` as the way to ask what the user is
  on now.~~ Done in the API description of `/focus` and `/next`, the README ("Which
  query to use"), the API reference and `llms.txt`. A `/focus` option that counts
  only one node's edges would duplicate `/next` from that node, so it was not added.
- Look at two-speed decay: keep a fast and a slow score, so an aside fades fast
  while the main thread stays.
- Pitch Caudal as the attention layer you do not have to build, not as a smarter
  ranker, until a benchmark shows a gain a heuristic cannot match. Candidates:
  multi-hop paths, and memory shared across sessions. The pitch the numbers support:
  "your agent finds what the user means 87% of the time with a quarter of the
  context, against 50% with the last messages".
- Ship the extraction prompt (`caudal_bench/extract.py`) with the integrations: the
  labelling rules decide whether Caudal works.

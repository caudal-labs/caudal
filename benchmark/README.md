# Caudal benchmark

Does Caudal help an agent know what the user means *right now*?

The benchmark replays chat sessions that move between topics. At chosen points the
user asks a question that refers to an item without naming it: "what's its weight?",
"going back to the cars, what was the range of the one I liked?". Each question (a
**probe**) has one right item (the **gold** item), which follows from the story of
the session, not from any method under test.

Each method ranks the items mentioned so far, and the gold item should come first.
The methods are Caudal, used in three ways, and five baselines. One baseline is a
hand-written heuristic that gets the same information as Caudal, so the results
show what Caudal adds over code a developer could write.

Results and conclusions: [RESULTS.md](RESULTS.md).

## Layers

| Layer | What it measures | LLM | Cost |
|---|---|---|---|
| Ranking | Does the method rank the gold item first? | none | free |
| Extraction | Ranking again, with entity labels that Claude Haiku 5.5 extracts from the text instead of the hand-made (oracle) labels | Claude Haiku 5.5 | about $1 |
| Answering | Each method picks 6 turns of context; Claude Sonnet 5.5 answers the probe from them; the answer is right when it contains the gold value | Claude Sonnet 5.5 | about $5.50 |

## Data

- `data/generated.jsonl`: 300 sessions from the generator, seed 7. The decay rate is
  tuned on this set.
- `data/heldout.jsonl`: 300 sessions, seed 8. Results are reported on this set.
- `data/hand.jsonl`: 5 hand-written sessions in looser language, built by
  `data/hand/sessions.py`. Five probes are examples, not statistics.

The generator (`caudal_bench/generate.py`) builds six **families** of sessions, 50 each:

| Family | Story | Probe |
|---|---|---|
| single | one topic | "what's its X?": the last item (control: recency wins) |
| aside | long topic A, then a one- or two-exchange aside about B | "ok, back to what we were doing, what's its X?": A's item |
| stale | long topic A, then a short topic B | "what's its X?": B's item |
| return | topic A, then a longer topic B | names A's topic: A's item |
| interleaved | A, B, A, B | names A's topic: A's item |
| drop | topic A, then B, then the user drops B | "what was the X of the one I liked?": A's item |

Item names are made up, so the answering model cannot know them from training.

## How turns become Caudal events

`caudal_bench/events.py` defines one rule, used for the oracle labels and for the
extracted labels:

- the user node (`user:me`) gets an edge to each entity a turn mentions: intensity
  1.0 for a user turn, 0.5 for an assistant turn, doubled when the user states a
  decision ("let's go with X");
- entities mentioned in the same turn get edges in both directions;
- an entity the user drops gets a modulation with attention 0.05.

The baselines use the same intensities and the same decay rate as the server.

## Methods

| Method | How it ranks |
|---|---|
| recency | last mention |
| frequency | number of mentions |
| decayed | mentions weighted by intensity and decayed by age |
| bm25 | best keyword match between the probe and a turn that mentions the item |
| bm25+decayed | `decayed`, counted only over the 8 turns that best match the probe |
| decayed+cue+drop | `decayed`, counted only over turns that mention the probe's cue (a topic it names), with dropped items at 5%: the hand-written rival to Caudal |
| caudal-focus | Caudal `/focus` |
| caudal | `/next` from the cue when the probe names one, otherwise `/focus` |
| caudal-user | `/next` from the cue when the probe names one, otherwise `/next` from the user node |

A tie at the top counts as 1/n correct, and the reciprocal rank is averaged over every
order of the ties, so no method gains from how ties happen to break.

## Run it

Requirements: Docker and [uv](https://docs.astral.sh/uv/).

```bash
cd benchmark
./scripts/caudal-up.sh            # build the server jar and start Caudal on :18080
uv run pytest                      # unit tests, no server needed
./scripts/run-ranking.sh           # every ranking result: sweep, held-out, hand-written
```

`caudal-up.sh` starts the server with `CAUDAL_DECAY_CLOCK=event`, so a replayed
session decays from its own timestamps (see the server's `caudal.decay-clock`
setting). The benchmark refuses to run against a server that ignores timestamps.
`--decay-per-bucket` (or `CAUDAL_DECAY_PER_BUCKET`) sets the decay for every method.
Each Caudal space gets the same rate as its own half-life through
`PUT /spaces/{id}/settings`, so the server keeps its default and needs no restart:

```bash
uv run caudal-bench rank --sessions data/heldout.jsonl --decay-per-bucket 0.1591   # half-life 2 minutes
```

The LLM layers need Anthropic credentials (`ant auth login`, or set
`ANTHROPIC_API_KEY`). Without `--yes` they print a cost estimate and send nothing:

```bash
uv sync --extra llm
uv run caudal-bench extract --sessions data/heldout.jsonl           # estimate only
uv run caudal-bench extract --sessions data/heldout.jsonl --yes     # writes data/heldout.extracted.jsonl
uv run caudal-bench rank --sessions data/heldout.extracted.jsonl
uv run caudal-bench answer --sessions data/heldout.extracted.jsonl --yes
```

Responses are cached in `.cache/llm`, so a rerun costs nothing.

## Limitations

- The generated text comes from templates. The hand-written sessions are looser,
  but there are only five.
- Extraction gets the session's list of entities up front. A real integration also
  has to create ids for entities it has not seen.
- Each session has one probe, and every probe asks for one attribute of one item.
- The tasks need one hop: a topic to its items. They do not test multi-hop pathways
  or memory across sessions.

## The README demo

`demo/record.py` replays a short chat into Caudal frame by frame and asks Claude Sonnet 5.5 the final question with and without Caudal's context (two calls, under $0.01); `demo/render.py` turns the result into `docs/assets/caudal-demo.gif`.

```bash
./scripts/caudal-up.sh
uv run --extra llm python demo/record.py
uv run --with pillow python demo/render.py
```

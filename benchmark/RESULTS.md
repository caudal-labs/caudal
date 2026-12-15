# Benchmark results

**The question:** when a user changes topic and later refers back without naming the
thing ("what was the range of the one I liked?"), does the agent work out what they
mean?

**The short answer:** with Caudal choosing which lines of the chat the model sees,
Claude Sonnet 5.5 finds the right item **87%** of the time from 5.6 lines. With the
last 6 messages it finds it 50% of the time; with the whole 24-line chat, 99%.

| Context the model gets | Lines of chat | Finds the item the user means |
|---|---:|---:|
| The last 6 messages | 6 | 50% |
| Keyword search (BM25) | 6 | 27% |
| **Caudal** | **5.6** | **87%** |
| A hand-written heuristic, same idea as Caudal | 5.6 | 88% |
| The whole conversation | 24 | 99% |

## What we found

1. **Caudal gets most of the way to "show everything" with a quarter of the context.**
2. **For chat, forget fast.** With scores halving every 2 minutes, Caudal ranks the
   right item first 86% of the time. With the default of 13.5 minutes, 59%.
3. **Ask `/next` from the user or the topic, not `/focus`.** 86% against 55%.
4. **A hand-written heuristic built on the same idea does as well (88%).** Caudal's
   value on this test is not a smarter ranking. It's that you don't have to write,
   store, tune and serve that heuristic in every agent.
5. **The labels Caudal needs can come from a small model.** Claude Haiku 5.5 read the
   raw chat and wrote them: 85%, against 86% with perfect hand-made labels. But only
   once its instructions were precise; a vaguer first prompt scored 63%.

What this test doesn't cover yet: paths across several steps, and memory shared
across sessions and agents, which are things a hand-written heuristic can't do easily.

---

## The test in one minute

We generated chats that move between topics. At the end, the user asks a question
that refers to an item without naming it. Each question has one right item, which
follows from the story of the chat. One of the 300, shortened (`drop-000` in
`data/heldout.jsonl`):

> **User:** I'm shopping for bikes.
>
> **Assistant:** For bikes, I'd look at the Ridgeline 29, the Cirrus Road and the Urbo Fold.
>
> *... four lines comparing gears and prices ...*
>
> **User:** The Cirrus Road looks like the one for me.
>
> **User:** Different subject: I need to look at espresso machines.
>
> *... a dozen lines about espresso machines, ending with "the Torre Pro looks like the one for me" ...*
>
> **User:** Forget the espresso machines, I'm not getting one after all.
>
> **User:** Ok. So what was the weight of the one I liked?
>
> Right item: the Cirrus Road (8.6 kg). The Torre Pro is more recent, but the user
> dropped that topic.

There are six kinds of chat, 50 of each, so 300 questions in total:

| Kind of chat | What happens | The user then asks about | Why it's hard |
|---|---|---|---|
| One topic | One topic only | The last item | The control: the most recent item is right |
| Short aside | A long topic, then one or two lines about something else | The long topic's item ("ok, back to what we were doing") | The aside is more recent, but it's not what matters |
| Recent switch | A long topic, then a short new one | The new topic's item | The old topic has more mentions, but it's over |
| Return | Topic A, then a longer topic B | Topic A, by name | A is older and was mentioned less |
| Back and forth | A, B, A, B | Topic A, by name | Both topics are equally fresh |
| Dropped topic | A, then B, then "forget B" | "The one I liked" in A | B is more recent, but the user dropped it |

Item names are made up, so the model can't know them from training. The tuning (such
as choosing the half-life) used one set of 300 chats; every result here is on a
second set of 300 that the tuning never saw. Numbers in brackets are 95% intervals:
with another 300 chats like these, the result would most likely fall in that range.

### The methods

Each method ranks the items mentioned so far; the right item should come first. The
"Name in the files" column is how each method appears in `results/` and the code.

| Method | Name in the files | How it ranks |
|---|---|---|
| **Caudal** | `caudal-user` | `/next` from the topic the question names; if it names none, `/next` from the user. The way we recommend |
| Caudal, falling back to `/focus` | `caudal` | `/next` from the topic the question names; if none, `/focus` |
| Caudal, `/focus` only | `caudal-focus` | `/focus` for the whole space |
| **Hand-written heuristic** | `decayed+cue+drop` | A fading score per item, counted only over lines about the topic the question names, with dropped items turned down. The rival a developer would write |
| Fading score | `decayed` | Every mention counts, and counts less as it gets older |
| Most recent | `recency` | The item mentioned last |
| Most mentioned | `frequency` | The item mentioned most often |
| Keyword search | `bm25` | The line that best matches the question's words |
| Keyword search, then fading score | `bm25+decayed` | A fading score over the 8 lines that best match the question |

Caudal and the heuristic get the same information: which entities each line
mentions, who said it, and whether the user chose or dropped something. See
[README.md](README.md#how-turns-become-caudal-events) for how lines become events.

---

## Finding 1: in an agent, a quarter of the context is enough

Each method picks about 6 lines of the chat. Claude Sonnet 5.5 reads only those
lines, then says which item the user means and answers the question. Caudal forgets
with a 2-minute half-life, and the labels come from Claude Haiku 5.5, not from hand.

| Context the model gets | Lines | Names the right item | Gives the right answer |
|---|---:|---:|---:|
| The whole conversation | 24.3 | 99% | 97% |
| Hand-written heuristic | 5.6 | 88% | 62% |
| **Caudal** | **5.6** | **87%** | **62%** |
| Hand-written heuristic, plus keyword lines | 5.6 | 72% | 81% |
| Caudal, plus keyword lines | 5.6 | 70% | 81% |
| The last 6 messages | 6 | 50% | 17% |
| Keyword search | 6 | 27% | 67% |

"Gives the right answer" counts only the 144 questions whose answer the chat states
(such as the weight). In the other 156, nobody could know it.

How the lines are picked: keep the last 2 lines, then add lines about the item the
method ranks first, most recent first. The "plus keyword lines" versions add the
item's lines that best match the question's words instead. That brings in the line
that states the answer (62% → 81%), but often loses the line where the user chose the
item, so the model more often names the wrong one (87% → 70%). A context that keeps
both lines is the next thing to try.

## Finding 2: for chat, forget fast

The half-life is how long it takes a score to halve. A short half-life gets "recent
switch" right but "short aside" wrong: the few lines of an aside are so fresh that
they outweigh the long topic before it. A long half-life does the opposite: the old
topic keeps its weight, so the aside stays behind, but so does a real switch. Caudal, falling back to `/focus`, on the tuning set:

| Half-life | One topic | Short aside | Recent switch | Return | Back and forth | Dropped | All |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 minute | 94% | **22%** | 98% | 84% | 88% | 72% | 76% |
| **2 minutes** | 80% | 76% | 94% | 76% | 82% | 76% | **81%** |
| 4 minutes | 74% | 78% | 54% | 56% | 80% | 70% | 69% |
| 13.5 minutes (default) | 68% | 76% | **4%** | 52% | 70% | 66% | 56% |

We chose 2 minutes because it keeps every kind of chat at 76% or above. At 13.5
minutes, nothing handles "recent switch": a topic the user moved to a few minutes ago
can't outweigh ten minutes of older talk. The default stays 13.5 minutes because it
suits coding sessions, the MCP server and the hooks; chat apps should set 2 minutes.

## Finding 3: ask `/next`, not `/focus`

`/focus` adds up every link that touches an item, so items that a line lists or
compares together score high even if nobody chose them. `/next` from the user counts
only the user's own links. Held-out set, 2-minute half-life:

| How Caudal is asked | Ranks the right item first |
|---|---:|
| **`/next` from the topic, else from the user** | **86%** |
| `/next` from the topic, else `/focus` | 81% |
| `/focus` only | 55% |

## Finding 4: a hand-written heuristic does as well

| Method | Ranks the right item first |
|---|---:|
| Hand-written heuristic | 88% (84–91%) |
| **Caudal** | **86%** (82–90%) |
| Fading score alone | 44% |
| Most mentioned | 34% |
| Keyword search, then fading score | 34% |
| Most recent | 33% |
| Keyword search | 28% |

Caudal never gets a question right that the heuristic misses. The heuristic is right
on 6 that Caudal misses, and all 6 come from Caudal counting time in 30-second steps:
give the heuristic the same steps and it also scores 86%. The simple methods (most
recent, most mentioned, keyword search) stay near a third: each one handles some
kinds of chat and fails the others.

## Finding 5: labels from a small model work, if the instructions are precise

In a real agent nobody labels the chat by hand. Claude Haiku 5.5 read each line, the
line before it and the list of entities in the chat, and wrote which entities the
line refers to, what the user dropped, and what the user chose.

How often its labels were right, first prompt against final prompt:

| Label | First prompt | Final prompt |
|---|---|---|
| Entities a line mentions | 98% right, 99% found | 98% right, 98% found |
| What the user dropped | **30% right, 37% found** | 80% right, 100% found |
| What the user chose | 100% right, 100% found | 100% right, 100% found |
| The topic a question names | 97% right, 100% found | 97% right, 100% found |

"Right" is the share of the labels it wrote that were correct (precision); "found" is
the share of the correct labels it wrote (recall). The first prompt dropped only the
topic in "forget the cars", not the cars in it, and took any change of subject as a
drop. Ranking on those labels scored 63%. The final prompt states both rules, and was
checked on 30 tuning chats before it ran on the held-out set.

Ranking on the final prompt's labels, 2-minute half-life:

| Method | With Haiku's labels | With hand-made labels |
|---|---:|---:|
| Hand-written heuristic | 87% | 88% |
| **Caudal** | **85%** | **86%** |
| Caudal, falling back to `/focus` | 81% | 81% |
| Most recent | 33% | 33% |

The prompt is [caudal_bench/extract.py](caudal_bench/extract.py). The labelling rules
decide whether Caudal works, so start from it.

---

## Five hand-written chats

The generated chats come from templates. These five are looser, written by hand. Five
questions are examples, not statistics. "Right" means Caudal and the hand-written
heuristic both rank the right item first.

| Chat | Kind | 2-minute half-life | 13.5-minute half-life |
|---|---|---|---|
| Offsite: a refund question in the middle of picking a venue | Short aside | Every fading method wrong | Right |
| Incident: a payment bug, a docs detour, then back | Return | Right | Right |
| Dinner: a long recipe talk, then a short wine choice | Recent switch | Right | Every fading method wrong; only "most recent" right |
| Relocation: two job offers, then a dropped move | Dropped topic | Right | Right |
| Schools: kindergartens and camps in turns | Back and forth | Caudal right, heuristic tied | Caudal right, heuristic tied |

The offsite and dinner chats show the same trade-off as Finding 2.

## Cost

The model calls cost about $6.80 in total, including a first answering run whose
test was flawed: its questions asked for answers the chat never stated
(`results/v1/`).

---

## Every table in full

Every number above comes from these tables. Each row is a method; each column a kind
of chat; "All" is all 300 questions, with its 95% interval.

<details>
<summary>In an agent: Claude Sonnet 5.5 answers from the chosen lines (held-out set, Haiku's labels, 2-minute half-life)</summary>

| Method | Lines | One topic | Short aside | Recent switch | Return | Back and forth | Dropped | **Names the right item** | **Gives the right answer** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| The whole conversation (`full`) | 24.3 | 100% | 100% | 100% | 100% | 98% | 96% | **99%** (98–100) | **97%** (94–99) |
| Hand-written heuristic (`decayed+cue+drop`) | 5.6 | 100% | 68% | 100% | 80% | 84% | 96% | **88%** (84–91) | **62%** (55–70) |
| Caudal (`caudal-user`) | 5.6 | 100% | 68% | 100% | 72% | 84% | 96% | **87%** (83–90) | **62%** (54–69) |
| Heuristic plus keyword lines (`decayed+cue+drop+bm25`) | 5.6 | 100% | 56% | 100% | 48% | 48% | 82% | **72%** (67–77) | **81%** (74–87) |
| Caudal plus keyword lines (`caudal-user+bm25`) | 5.6 | 100% | 56% | 100% | 36% | 48% | 82% | **70%** (65–75) | **81%** (75–88) |
| The last 6 messages (`last`) | 6.0 | 100% | 98% | 100% | 0% | 0% | 0% | **50%** (44–56) | **17%** (11–24) |
| Keyword search (`bm25`) | 6.0 | 82% | 32% | 34% | 4% | 6% | 6% | **27%** (22–33) | **67%** (60–75) |

</details>

<details>
<summary>Ranking, held-out set, 2-minute half-life, hand-made labels</summary>

| Method | One topic | Short aside | Recent switch | Return | Back and forth | Dropped | **All** |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hand-written heuristic (`decayed+cue+drop`) | 96% | 72% | 98% | 80% | 84% | 96% | **88%** (84–91) |
| Caudal (`caudal-user`) | 96% | 70% | 96% | 72% | 84% | 96% | **86%** (82–90) |
| Caudal, falling back to `/focus` (`caudal`) | 86% | 72% | 86% | 72% | 84% | 84% | **81%** (76–85) |
| Caudal, `/focus` only (`caudal-focus`) | 86% | 72% | 86% | 0% | 0% | 84% | **55%** (49–61) |
| Fading score (`decayed`) | 96% | 72% | 98% | 0% | 0% | 0% | **44%** (39–50) |
| Keyword search, then fading score (`bm25+decayed`) | 52% | 32% | 42% | 23% | 34% | 24% | **34%** (29–40) |
| Most mentioned (`frequency`) | 60% | 56% | 0% | 12% | 37% | 41% | **34%** (30–39) |
| Most recent (`recency`) | 100% | 0% | 100% | 0% | 0% | 0% | **33%** (28–39) |
| Keyword search (`bm25`) | 33% | 28% | 21% | 28% | 31% | 26% | **28%** (24–32) |

</details>

<details>
<summary>Ranking, held-out set, default 13.5-minute half-life, hand-made labels</summary>

| Method | One topic | Short aside | Recent switch | Return | Back and forth | Dropped | **All** |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hand-written heuristic (`decayed+cue+drop`) | 80% | 68% | 2% | 62% | 74% | 68% | **59%** (53–65) |
| Caudal (`caudal-user`) | 80% | 68% | 2% | 62% | 74% | 68% | **59%** (53–65) |
| Caudal, falling back to `/focus` (`caudal`) | 72% | 62% | 2% | 62% | 74% | 60% | **55%** (50–61) |
| Caudal, `/focus` only (`caudal-focus`) | 72% | 62% | 2% | 10% | 32% | 60% | **40%** (34–46) |
| Fading score (`decayed`) | 80% | 68% | 2% | 6% | 30% | 42% | **38%** (33–44) |

</details>

<details>
<summary>Ranking, held-out set, 2-minute half-life, Haiku's labels</summary>

| Method | One topic | Short aside | Recent switch | Return | Back and forth | Dropped | **All** |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hand-written heuristic (`decayed+cue+drop`) | 92% | 72% | 96% | 80% | 84% | 96% | **87%** (83–90) |
| Caudal (`caudal-user`) | 92% | 70% | 92% | 76% | 84% | 96% | **85%** (81–89) |
| Caudal, falling back to `/focus` (`caudal`) | 82% | 76% | 84% | 76% | 84% | 82% | **81%** (76–85) |
| Most recent (`recency`) | 100% | 0% | 100% | 0% | 0% | 0% | **33%** (28–39) |

</details>

<details>
<summary>Half-life sweep on the tuning set: ranks the right item first, all 300 questions</summary>

| Method | 1 min | 2 min | 4 min | 8 min | 13.5 min | 30 min |
|---|---:|---:|---:|---:|---:|---:|
| Hand-written heuristic (`decayed+cue+drop`) | 85% | 83% | 74% | 61% | 58% | 55% |
| Caudal (`caudal-user`) | 83% | 83% | 74% | 61% | 58% | 55% |
| Caudal, falling back to `/focus` (`caudal`) | 76% | 81% | 69% | 59% | 56% | 55% |
| Caudal, `/focus` only (`caudal-focus`) | 48% | 54% | 46% | 42% | 41% | 42% |

Every kind of chat at every half-life: `results/sweep.md`.

</details>

Raw outputs for every run, question by question, are in [results/](results).

---

## What this means for Caudal

- ~~Change the default decay for chat, or document a rate per use case.~~ Done:
  each space can have its own half-life (`PUT /spaces/{id}/settings`
  `{"halfLifeSeconds": 120}`), and `CAUDAL_HALF_LIFE` sets the server default in
  plain time. The README suggests a half-life per use case. Rerun with the server at
  its default and each benchmark space set to 2 minutes: Caudal 86% with hand-made
  labels and 86% with Haiku's, as with the server-wide setting. Smaller time steps
  are still open: changing the step size on a server with data would corrupt stored
  scores, so it needs a migration first.
- ~~Document `/next?src=<user or session node>` as the way to ask what the user is
  on now.~~ Done in the API description of `/focus` and `/next`, the README ("Which
  query to use"), the API reference and `llms.txt`. A `/focus` option that counts
  only one node's links would duplicate `/next` from that node, so it was not added.
- Look at two-speed decay: keep a fast and a slow score, so an aside fades fast
  while the main thread stays.
- Present Caudal as the attention layer you don't have to build, not as a smarter
  ranker, until a benchmark shows a gain a heuristic can't match. Candidates:
  paths across several steps, and memory shared across sessions.
- Ship the extraction prompt (`caudal_bench/extract.py`) with the integrations: the
  labelling rules decide whether Caudal works.

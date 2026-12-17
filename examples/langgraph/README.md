# Caudal in a LangGraph agent

A chat agent built with [LangGraph](https://github.com/langchain-ai/langgraph) that uses Caudal to choose which earlier turns go into the prompt. It doesn't send the whole chat or only the last few messages. Caudal runs inside the agent with `pip install caudal`, so there is no server to start.

```mermaid
flowchart LR
    M[user message] --> O[observe] --> R[recall] --> A[answer]
    O -- "events: entities the message names" --> C[(Caudal)]
    R -- "what matters now?" --> C
```

| Step | What it does |
|---|---|
| `observe` | Claude Haiku 5.5 lists the entities the message refers to, such as `topic:strollers` and `product:koala-trek`. Caudal records them. A stated choice ("I like X best") counts double, and "forget X" turns X down. |
| `recall` | Caudal picks the item that matters now. It looks first among the items the message names, then within the topic it names ("back to the strollers"), then at the user's overall focus. It then takes the turns about that item, plus the last 2 turns, up to 6. |
| `answer` | Claude Opus 5.5 replies from those turns only. The entities in its reply are recorded at half strength. |

These are the conventions the [benchmark](../../benchmark/RESULTS.md) measured. Context picked this way found the item the user meant 87% of the time, compared with 50% for the last 6 messages.

## Run it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and Claude API credentials: `ant auth login`, or set `ANTHROPIC_API_KEY`.

Run these commands from the repository root. `--with-editable ./python` uses the source in this
checkout, so the example can use APIs such as `recall()` before they are
released on PyPI.

```bash
uv run --with-editable ./python examples/langgraph/agent.py          # a scripted chat
uv run --with-editable ./python examples/langgraph/agent.py --chat   # talk to it yourself
```

The scripted chat compares two strollers, chooses one, talks about cars for three turns, then asks "Back to the strollers: how much did the one I liked weigh?". From a real run:

```text
user       Seven seats sounds useful. How big is the Norte Max's boot?
prompt     2 of 10 earlier turns: The Velora Sport has 5 seats and does 6. | The Norte Max seats two more (7 vs. 5),
assistant  The earlier messages don't mention the Norte Max's boot size, so I can't tell you its capacity. ...

user       Ok. Back to the strollers: how much did the one I liked weigh?
prompt     6 of 12 earlier turns: At 7.3 kg, the Koala Trek's weight is th | There's also the Brisa Duo at 9.8 kg, it | I like the Koala Trek best, lighter for  | ...
assistant  The Koala Trek, the one you liked, weighs 7.3 kg, about 2.5 kg lighter than the Brisa Duo.
```

A full run costs a few cents.

Caudal saves to `~/.caudal/caudal.db`; set `CAUDAL_DB` to use another file. The demo deletes its space when it ends. To use a Caudal server instead, set `CAUDAL_URL` and `CAUDAL_API_KEY`. The code doesn't change.

## Use it in your own agent

The Caudal parts are two small functions in [agent.py](agent.py):
- `record()` sends one event from the user to each entity, plus one between each pair of entities named together. Those pair events are what let `next()` from a topic find its items.
- `pick()` chooses the turns.

For a chat, a 2-minute half-life worked best in the benchmark: `CAUDAL_HALF_LIFE=2m`.

The entity ids come from the model, so the same thing can get two ids ("product:koala" and "product:koala-trek"). The extraction prompt shows the model the ids Caudal already has, so it can reuse them.

## Test

The tests use fake models, so they need no API key:

```bash
uv run --with pytest --with-editable ./python --with langgraph --with anthropic pytest examples/langgraph
```

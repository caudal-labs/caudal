# Return to a topic with the OpenAI Agents SDK

A buyer chose 300 units, asked for a price on 350, then talked about
delivery. After a restart they ask, “Back to stock. Which plan did I choose?”
Their last decision was about rail. The last quantity they mentioned was 350.

## Try it

From the repository root, use [uv](https://docs.astral.sh/uv/) and Python
3.11 or later. Pick an unused private folder for the SQLite file.

```sh
uv run examples/openai_agents/stock_agent.py remember my-shop
uv run examples/openai_agents/stock_agent.py ask my-shop
```

The two commands run in separate processes. The second prints the input
the model saw and quotes the choice.

```text
Prompt
  For stock, price 300 units.
  I choose 300 units for stock.
  Back to stock. Which plan did I choose?
Answer I choose 300 units for stock.
```

The OpenAI Agents SDK runs with tracing off and a local test model. After uv downloads
the packages, the example needs no network, key or server.

## What the SDK does

1. **Observe.** On each new note, `RunHooks.on_agent_start` extracts a
   topic and items from a small vocabulary. It calls `Store.events` once.
   “I choose” counts twice. The two mentions of 300 units give it a score
   near 3. The later mention of 350 gives it a score near 1.
2. **Recall.** The SDK calls `RunConfig.call_model_input_filter` before
   the model. An explicit item wins. Otherwise `Store.next` ranks items
   under the topic. The filter keeps up to three matching notes and the
   new question. The original notes stay in the app.
3. **Answer.** `QuoteModel` can only quote evidence in that filtered
   prompt. The tests look at the prompt itself, so a plausible answer
   alone cannot pass.

The script supplies the same five notes from `NOTES` each time. Caudal
persists the links between topics and items. In an app, keep the user's
transcript and space separate from other users. This example handles
plain text in one agent turn. Tool calls and their results need to stay
together if you extend it.

## When a forecast arrives after the conversation

The shop ran a forecast while the buyer was away. Try this finished report
for the 300-unit choice. It adds one more line to the prompt.

```json
{"state":"succeeded","stock":300,"result":{"stockouts":49415,"trials":100000}}
```

Save it as `forecast.json`, then run

```sh
uv run examples/openai_agents/stock_agent.py ask my-shop --report forecast.json
```

You should also see “Stock ran out in 49,415 of 100,000 simulations.”
Change the report's stock to 350. The filter stops before the model
sees the mismatched result.

If you ran [the local forecast from Primitive Systems](https://github.com/primitivesystemsdev/examples/blob/db3a27deae01b0d5a84c44f75953ffe00c5deb88/python/first_worker/PROJECT.md#run-the-worker-without-http),
you can use the actual result after the worker exits. From that project,
with the original `revision` still set, export just the saved status.

```sh
python3 -EBS - "$revision" <<'PY'
import json, sys
from pathlib import Path
from first_worker import local

report = local.status(Path("first-worker.sqlite"), sys.argv[1])
if report["state"] != "succeeded":
    raise SystemExit("Check the existing forecast before continuing.")
with open("forecast.json", "x") as output:
    json.dump(report, output)
PY
```

Pass the path to that file to `--report`. Leave both databases where they are.
The stock count checks the example's two alternatives. In an application,
also verify the owner and exact report revision before passing any result
to the agent. A high score grants no access.

## Test

```sh
uv run --no-project --with ./python --with pytest --with openai-agents==0.30.0 python -m pytest -q examples/openai_agents
```

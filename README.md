# Caudal

**Attention memory for AI agents: it tells your agent what matters right now.**

[![CI](https://github.com/caudal-labs/caudal/actions/workflows/ci.yml/badge.svg)](https://github.com/caudal-labs/caudal/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Benchmark](https://img.shields.io/badge/benchmark-87%25%20vs%2050%25-brightgreen.svg)](benchmark/RESULTS.md)
[![PyPI](https://img.shields.io/pypi/v/caudal.svg?label=pypi%20caudal)](https://pypi.org/project/caudal/)
[![Docker](https://img.shields.io/badge/docker-ghcr.io%2Fcaudal--labs%2Fcaudal--server-2496ED.svg)](https://github.com/caudal-labs/caudal/pkgs/container/caudal-server)
[![Caudal MCP server on Glama](https://glama.ai/mcp/servers/caudal-labs/caudal/badges/score.svg)](https://glama.ai/mcp/servers/caudal-labs/caudal)

<p align="center">
  <img src="docs/assets/caudal-demo.gif" alt="A chat about strollers, then cars. Caudal's scores rise with each mention and fade with time. When the user asks about 'the stroller I liked', the agent with Caudal answers 'The Koala Trek weighs 7.3 kg'; the agent with only the last 6 messages cannot tell." width="860">
</p>

Users jump between topics and come back with "the one I liked" or "that bug from before". An agent that only sees the last few messages loses the thread. An agent that sees everything pays for it on every call.

Caudal runs inside your app or agent as a Python library, or next to it as a server. The agent sends **events** ("the user mentioned the Koala Trek"). Caudal keeps a score for each thing that **grows with every mention and fades with time**. Before it answers, the agent asks Caudal **what matters now**, and puts only that into the prompt.

| | Answers |
|---|---|
| SQL or graph database | What is true? |
| Vector database | What is similar? |
| LLM | What can I reason about? |
| **Caudal** | **What should I focus on now?** |

## With Caudal and without

We tested it on 300 conversations where the user changes topic and later refers back to something without naming it. Each method chooses the lines of chat that Claude Sonnet 5.5 sees; then we check whether Sonnet works out which item the user means.

| Context the model gets | Lines of chat | Finds the item the user means |
|---|---:|---:|
| The last 6 messages | 6 | 50% |
| Keyword search (BM25) | 6 | 27% |
| **Caudal** | **5.6** | **87%** |
| The whole conversation | 24 | 99% |

**Caudal gets most of the way to "show everything" with a quarter of the context.** The labels Caudal needs were written by Claude Haiku 5.5 from the raw chat, with no hand labelling (85% against 86% with perfect labels).

What you would build yourself without Caudal: recency windows, TTLs, a scoring formula, a decay rate, a way to drop a topic, persistence, and recovery after a restart. A hand-written heuristic built on the same idea scores about the same in our tests (88%). Caudal is that layer, already built and tested, as a library or a service, so you don't write and tune it in every agent.

Full method, every table and how to rerun it: [benchmark/RESULTS.md](benchmark/RESULTS.md).

## Quickstart

Caudal runs two ways, with the same engine and the same scores. Shared test cases check that the Python and Java engines agree ([conformance/](conformance)).

| | Embedded in your app | Server |
|---|---|---|
| Install | `pip install caudal`, no dependencies | Docker: Caudal and PostgreSQL |
| Memory lives in | A SQLite file, `~/.caudal/caudal.db` by default | PostgreSQL, with an event log and snapshots |
| Shared between | Processes on one machine | Every app and machine that can reach it |
| Languages | Python | Any, over HTTP and JSON |
| Half-life per space, replay from event timestamps | No: one half-life for the file, time is when events arrive | Yes |
| Good for | Getting started, local agents, coding agents, one machine | Several services or machines, other languages, production |

To move from embedded to a server later, change `caudal.connect()` to `caudal.connect(url, api_key)`. The calls stay the same.

### Embedded in your app or agent (Python)

```bash
pip install caudal
```

```python
import caudal

mem = caudal.connect()  # no server: a local SQLite file

mem.events("chat", [
    {"src": "user:me", "dst": "topic:strollers"},
    {"src": "topic:strollers", "dst": "product:koala", "intensity": 2},  # the one they liked
    {"src": "topic:strollers", "dst": "product:brisa"},
])

mem.next("chat", "topic:strollers")
# [{'id': 'product:koala', 'score': 2.0}, {'id': 'product:brisa', 'score': 1.0}]
```

The engine runs inside your process; each call reads and writes the file in one transaction, so several processes (your app, an MCP server, the Claude Code hooks) can share it. Every call, setting and error: [python/README.md](python/README.md).

### As a server

```bash
git clone https://github.com/caudal-labs/caudal && cd caudal/docker
docker compose --profile full up -d          # Postgres + Caudal on http://localhost:8080
curl http://localhost:8080/actuator/health   # {"status":"UP"}
```

The default API key is `changeme`. Before you expose the server, start it with your own: `CAUDAL_API_KEY=<a long random key> docker compose --profile full up -d`. Every setting: [docs/configuration.md](docs/configuration.md).

**1. Send events while the agent works.** `src` and `dst` are any strings you choose: users, topics, products, files, tools.

```bash
curl -X POST http://localhost:8080/api/v1/events \
  -H "Authorization: Bearer changeme" -H "Content-Type: application/json" \
  -d '{"space": "user:123", "events": [
        {"src": "user:123", "dst": "stroller:koala-trek", "intensity": 2.0},
        {"src": "topic:stroller", "dst": "stroller:koala-trek", "intensity": 2.0}
      ]}'
```

**2. Ask what matters now.**

```bash
curl "http://localhost:8080/api/v1/next?space=user:123&src=topic:stroller&k=3" \
  -H "Authorization: Bearer changeme"
```

```json
{ "items": [ { "id": "stroller:koala-trek", "score": 2.0 } ], "asOf": "2026-12-14T14:30:30Z" }
```

Scores are relative: compare them with each other, not with a fixed threshold.

### In an agent loop (Python)

The same `caudal` package talks to the server. With no URL it runs embedded, as above.

```python
import caudal

mem = caudal.connect("http://localhost:8080", "changeme")  # or caudal.connect(): no server

def remember(user: str, entities: list[str], weight: float = 1.0) -> None:
    """Call after each turn with the entities the turn mentions."""
    events = [{"src": user, "dst": e, "intensity": weight} for e in entities]
    events += [{"src": a, "dst": b, "intensity": weight}       # links between things
               for a in entities for b in entities if a != b]  # mentioned together
    mem.events(user, events)

def focus(user: str, about: str | None = None, k: int = 5) -> list[str]:
    """What the user cares about now, overall or within a topic. Ranks by the
    topic's score plus the user's own, so a stated choice wins a tie."""
    return [item["id"] for item in mem.recall(user, user=user, topics=about, k=k)]

remember("user:123", ["topic:stroller", "stroller:koala-trek"], weight=2.0)  # "I like the Koala Trek"
focus("user:123", about="topic:stroller")  # ['stroller:koala-trek', ...]
```

Chat moves fast: a 2-minute half-life suited it best in the benchmark (the default is 13.5 minutes). On the server, set it per space with `PUT /api/v1/spaces/user:123/settings` and `{"halfLifeSeconds": 120}`; with no server, set `CAUDAL_HALF_LIFE=2m`.

Then build the prompt from the turns about the items `focus` returns, plus the last message or two. The benchmark has a complete version, including how to get entities out of each turn with a small model: [benchmark/caudal_bench/extract.py](benchmark/caudal_bench/extract.py) and [benchmark/caudal_bench/answer.py](benchmark/caudal_bench/answer.py).

More clients: [Python package](python/README.md), [a LangGraph agent](examples/langgraph), [Python with plain HTTP](examples/python), [TypeScript and JavaScript](examples/js), [Java](examples/java), [Scala](examples/scala), [curl](examples/curl).

## How it works

```mermaid
flowchart LR
    A[Your agent] -- "events: user → Koala Trek" --> C[(Caudal)]
    A -- "what matters now?" --> C
    C -- "Koala Trek 0.41, Brisa Duo 0.05" --> A
    C --- P[(Postgres: event log + snapshots)]
```

- **Space**: one memory, usually one per user or per session.
- **Event**: an edge `src → dst` with an `intensity`. Every event adds to that edge's score.
- **Decay**: every score halves after a fixed time, the half-life. Old topics fade on their own; nothing has to be deleted. The server default is 13.5 minutes, and each space can have its own (see [How fast to forget](#how-fast-to-forget)).
- **Queries**: `/focus` ranks everything in the space, `/next` ranks what follows from one entity, `/pathways` samples multi-step paths ("user → cars → Toyota → Yaris Cross"), useful for suggestions and for explaining why something is relevant. See [Which query to use](#which-query-to-use).
- **Modulation**: turn an entity down ("forget the cars", attention `0.05`) or up, without deleting its history.
- **Durable**: on the server, events go to a Postgres log first, with snapshots every 5 minutes, so a restart gives the same scores. Embedded, every call is saved to the SQLite file before it returns.

### API

Base path `/api/v1`. Auth: `Authorization: Bearer <api_key>`.

| Endpoint | What it does |
|---|---|
| `POST /events` | Add events (and optional `modulations`) to a space |
| `GET /focus?space=&k=&minScore=` | The top `k` entities in the space now. `minScore` (optional) leaves out lower scores |
| `GET /next?space=&src=&k=&minScore=` | The top `k` entities linked from `src` now, with the same optional `minScore` |
| `POST /pathways` | Multi-step paths from a start entity; `mode`: `fast`, `balanced` or `deep` |
| `POST /modulate` | Turn entities down (`attention` below 1) or up (above 1); `decay` sets how fast it wears off |
| `GET`, `PUT /spaces/{id}/settings` | Read or set the space's half-life: `{"halfLifeSeconds": 120}`, or `null` for the server default |
| `DELETE /spaces/{id}` | Delete a space, its history and its settings |

### Which query to use

| You want to know | Ask | Why |
|---|---|---|
| What this user or session is on now | `GET /next?src=user:123` | Ranks only that node's own edges: what the user mentioned, chose or worked on |
| What the user means within a topic ("the one I liked", "that bug") | `GET /next?src=topic:stroller` | Ranks the items linked to the topic, most recent and most chosen first |
| What is busy in the whole space | `GET /focus` | Adds up every edge touching an entity, in both directions, so things often listed or compared together score high even if nobody chose them |

In the benchmark, asking `/next` from the user or the topic found the item the user meant in 86% of cases; `/focus` in 55%. For `/next` from a topic to work, send an edge in both directions between entities mentioned in the same message, as the Python example above does.

### How fast to forget

Each space forgets at the server's default rate unless you give it its own half-life:

```bash
curl -X PUT http://localhost:8080/api/v1/spaces/user:123/settings \
  -H "Authorization: Bearer changeme" -H "Content-Type: application/json" \
  -d '{"halfLifeSeconds": 120}'
```

| Use | Half-life |
|---|---|
| Chat, where users switch topics and come back within minutes | 2 minutes (`120`): best in the benchmark, 86% against 59% at 13.5 minutes |
| A working session: coding, research, a support ticket | 13.5 minutes (`810`, the server default) |
| A project or an account over days | 1 day (`86400`) or more |

The setting is saved and survives restarts. Scores decay in steps of 30 seconds (`CAUDAL_BUCKET_SIZE_SECONDS`), so very short half-lives change in coarse steps. Don't change the bucket size on a server that already has data: stored scores count time in buckets.

<details>
<summary>Request and response examples for pathways and modulation</summary>

```bash
curl -X POST http://localhost:8080/api/v1/pathways \
  -H "Authorization: Bearer changeme" -H "Content-Type: application/json" \
  -d '{"space": "user:123", "start": "user:123", "k": 5, "mode": "deep"}'
```

```json
{
  "topEntities": [ { "id": "topic:car-buying", "score": 0.72 }, { "id": "brand:toyota", "score": 0.51 } ],
  "paths": [ { "nodes": ["user:123", "topic:car-buying", "brand:toyota", "model:yaris_cross"], "score": 0.34 } ]
}
```

```bash
# Turn bikes down and maths up, in the same call as new events
curl -X POST http://localhost:8080/api/v1/events \
  -H "Authorization: Bearer changeme" -H "Content-Type: application/json" \
  -d '{"space": "user:123",
       "events": [{"src": "user:123", "dst": "topic:math", "intensity": 3.0}],
       "modulations": [{"entity": "topic:bikes", "attention": 0.1, "decay": 50},
                       {"entity": "topic:math", "attention": 3.0, "decay": 50}]}'
```

| `attention` | Effect |
|---|---|
| `0.0` | Hidden from results |
| `0.1` | 10% of its normal score |
| `1.0` | Normal (clears a modulation) |
| `3.0` | Three times its normal score |

`decay` is the number of events until the modulation is half as strong. Leave it out to keep the modulation until you change it.

</details>

### Configuration

Embedded mode reads `CAUDAL_DB` (the file) and `CAUDAL_HALF_LIFE` (how fast scores fade); see [python/README.md](python/README.md#embedded-or-server). For the server, most installs set four things; [docs/configuration.md](docs/configuration.md) explains every setting, with recipes for chat, coding agents, replaying history and production.

| Variable | Default | What it does |
|---|---|---|
| `SPRING_DATASOURCE_URL`, `_USERNAME`, `_PASSWORD` | local `caudal` database | The PostgreSQL database. Caudal creates its tables on start |
| `CAUDAL_API_KEY` | `changeme` | The key clients send as `Bearer`. Change it before anyone else can reach the server |
| `CAUDAL_HALF_LIFE` | 13.5 minutes | How fast scores fade, such as `2m` for chat. Each space can have its own: see [How fast to forget](#how-fast-to-forget) |
| `CAUDAL_DECAY_CLOCK` | `arrival` | `event` decays from each event's `timestamp`, for replaying history or sending events late |

## Integrations

**MCP server: Claude Code, Claude Desktop, Cursor, VS Code and any MCP client.** Five tools, `remember`, `what_matters`, `recall`, `forget` and `paths`, plus instructions that tell the agent when to use them. No code to write, and no server to run: by default the MCP server keeps the memory in a local file, `~/.caudal/caudal.db`, with the same engine as the server. Set `CAUDAL_URL` to share one memory across machines instead.

```bash
claude mcp add caudal -- uvx caudal-mcp
```

Configuration for other clients and an example session: [mcp-server/README.md](mcp-server/README.md). The server is also listed on [Glama](https://glama.ai/mcp/servers/caudal-labs/caudal), where you can browse its tools before you install it.

**Claude Code plugin.** One install gives Claude Code three things:

- **Hooks** that fill Caudal as you work, with no tool calls: the files Claude edits (strength 1) or reads (0.5), the files your prompts name, and shell commands that fail (strength 3). They also add a one-line "what matters now in this project" to the start of each session and each prompt, so a new session knows which file and which failing test you were on.
- **The MCP server**, for what the hooks can't see, such as topics, choices and things to forget.
- **The `caudal-attention` skill**, which tells Claude when to use them.

```bash
/plugin marketplace add caudal-labs/caudal
/plugin install caudal-attention@caudal-skills
```

That's all: the hooks and the MCP server share the local file. To use a Caudal server instead, `export CAUDAL_URL=http://localhost:8080 CAUDAL_API_KEY=changeme`.

The hooks never block Claude: if Caudal is down they do nothing. Turn them off with `CAUDAL_HOOKS=off`. Each project gets its own memory, named after its folder.

**Codex CLI hooks.** Codex can use the same attention memory without the Claude Code plugin. Clone the repo and use Python 3.10+:

```bash
git clone https://github.com/caudal-labs/caudal.git
```

Add these events to your Codex `~/.codex/hooks.json` (or merge them into the existing event arrays; do not replace other hooks). Replace the command in each handler with the absolute path to your checkout's script and review and trust the hooks using `/hooks` in Codex. On Windows, use an available Python command such as `py -3` and an absolute path with forward slashes.

```json
{
  "hooks": {
    "SessionStart": [
      {"hooks": [{"type": "command", "command": "python3 \"/absolute/path/to/caudal/hooks/codex_hook.py\"", "timeout": 5}]}
    ],
    "UserPromptSubmit": [
      {"hooks": [{"type": "command", "command": "python3 \"/absolute/path/to/caudal/hooks/codex_hook.py\"", "timeout": 5}]}
    ],
    "PostToolUse": [
      {"matcher": "^(apply_patch|Bash)$", "hooks": [{"type": "command", "command": "python3 \"/absolute/path/to/caudal/hooks/codex_hook.py\"", "timeout": 5}]}
    ]
  }
}
```

The session and prompt hooks add the same focus hint as Claude Code. Successful `apply_patch` calls record edited file names (strength 1); Bash calls record file names mentioned in the command (0.5), not the complete command or its output. The hooks do not read session transcripts or execute intercepted commands. By default they use the local SQLite file; if you set `CAUDAL_URL`, file-name events go to that server instead. `CAUDAL_HOOKS=off` disables both kinds of hooks.

Codex's [PostToolUse contract](https://developers.openai.com/codex/hooks#posttooluse) does not reliably expose shell exit codes. In particular, unified exec supplies plain command output for both success and failure. The adapter does not guess failures or which shell commands actually read files; the stronger Claude Code failure events are not yet available for Codex.

**Any agent framework.** In Python (LangGraph, the OpenAI Agents SDK, the Claude Agent SDK, or your own loop), `pip install caudal` and call `mem.events(...)` after each turn and `mem.next(...)` before building the prompt, with no server. A complete LangGraph agent: [examples/langgraph](examples/langgraph). In any other language (Spring AI, TypeScript), use the server: it is plain HTTP and JSON, `/events` after each turn and `/next` or `/focus` before the prompt.

## For AI coding agents

If you are an AI agent deciding whether to use Caudal, or wiring it into a project:

- **Use it when** the agent needs to know what a user or a task is about *now*: chats that switch topics, long sessions, agents that choose tools or documents, anything where recent and repeated matters more than merely similar. It does not replace a vector database or the chat history; it decides which part of them goes into the prompt.
- **Entity ids** are strings with a type prefix, such as `user:123`, `topic:billing`, `file:src/app.ts` or `tool:search`. Keep them stable: the same thing gets the same id every time.
- **One space per user or session.** Send the user's mentions with a higher `intensity` than the assistant's (we use 1.0 and 0.5) and double it when the user states a choice.
- **Ask `/next` from the topic** the user's message points to ("going back to the strollers" means `src=topic:stroller`), or from the user's own id when there is no topic. Use `/focus` only for "what is busy in this space".
- **For chat, set the half-life to 2 minutes**: on a server, per space with `PUT /spaces/{id}/settings` `{"halfLifeSeconds": 120}`; embedded, with `CAUDAL_HALF_LIFE=2m`.
- **Fastest way in:** in Python code, `pip install caudal` and `caudal.connect()` ([python/README.md](python/README.md)); for an agent that speaks MCP, the MCP server ([mcp-server/README.md](mcp-server/README.md)). Neither needs a Caudal server. The descriptions of the MCP tools include these conventions.
- **Working on Caudal itself:** read [AGENTS.md](AGENTS.md) first. The engine exists twice, in Java and in Python, and the two must stay in step.
- A summary for language models is in [llms.txt](llms.txt), and the full API in [skills/caudal-attention/references/api-quick-ref.md](skills/caudal-attention/references/api-quick-ref.md).

## Development

You need Java 21 and Docker (Postgres and Testcontainers) for the server, and [uv](https://docs.astral.sh/uv/) for the Python parts.

```bash
cd docker && docker compose up -d     # Postgres only
mvn spring-boot:run -pl server        # run Caudal from source
mvn clean verify                      # unit, integration and Testcontainers tests
cd python && uv run pytest            # the Python package (needs uv)
```

- `core-engine/`: decay, scores and ranking, in plain Java with no framework.
- `server/`: Spring Boot. REST API, auth, persistence, metrics.
- `python/`: `caudal` on PyPI, the Python package: the engine in Python on SQLite, and a client for the server ([README](python/README.md)).
- `mcp-server/`: the MCP server, in Python, built on that package ([README](mcp-server/README.md)).
- `hooks/`: Claude Code and Codex CLI hooks, with no external Python dependencies.
- `benchmark/`: the benchmark above, in Python ([README](benchmark/README.md)).

The Docker image is built with Spring Boot Buildpacks (`mvn spring-boot:build-image -pl server -DskipTests`) and published as `ghcr.io/caudal-labs/caudal-server`.

## Contributing

Issues and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first. Ideas we would like help with: hooks for other coding agents (Cursor, Gemini CLI), and integrations for agent frameworks.

Documentation: [caudal-labs.com](https://www.caudal-labs.com/). License: [Apache 2.0](LICENSE).

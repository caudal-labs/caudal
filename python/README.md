# caudal

[![PyPI](https://img.shields.io/pypi/v/caudal.svg)](https://pypi.org/project/caudal/)

Attention memory for AI agents, in Python. [Caudal](https://github.com/caudal-labs/caudal) keeps a score for each link between entities (a topic, a file, a product, a person). The score grows each time the link comes up and fades with time, so the memory can tell your agent what matters right now.

- **No dependencies.** It needs only the standard library and Python 3.10 or later.
- **No server.** By default it runs in your process and saves to a SQLite file.
- **Same answers as the server.** When you outgrow one machine, point it at a [Caudal server](https://github.com/caudal-labs/caudal#quickstart). The same calls give the same scores: [shared test cases](https://github.com/caudal-labs/caudal/tree/main/conformance) run against both engines.

```bash
pip install caudal
```

## Use it

```python
import caudal

mem = caudal.connect()  # ~/.caudal/caudal.db

mem.events("chat", [
    {"src": "user:me", "dst": "topic:strollers"},
    {"src": "topic:strollers", "dst": "product:koala", "intensity": 2},  # the one they liked
    {"src": "topic:strollers", "dst": "product:brisa"},
    {"src": "user:me", "dst": "topic:cars"},
])

mem.next("chat", "topic:strollers")
# [{'id': 'product:koala', 'score': 2.0}, {'id': 'product:brisa', 'score': 1.0}]

mem.modulate("chat", [{"entity": "topic:cars", "attention": 0.05}])  # "forget the cars"
mem.next("chat", "user:me")
# [{'id': 'topic:strollers', 'score': 1.0}, {'id': 'topic:cars', 'score': 0.05}]
```

After about 13.5 minutes (the default half-life), every score above is half as big. Rank by comparing scores with each other, not with a fixed number.

## The calls

A space is a separate memory, such as one per user, chat or project. Entity ids are any strings. A type prefix such as `topic:` or `file:` keeps them readable.

| Call | What it does |
|---|---|
| `events(space, events)` | Record events. Each one is `{"src", "dst"}`, plus `intensity` (default 1) and `type` if you want them. |
| `next(space, src, k=10, min_score=0)` | What is linked from `src` now, best first. Items that score below `min_score` are left out. |
| `focus(space, k=10, min_score=0)` | What matters most in the whole space now. Items that score below `min_score` are left out. |
| `recall(space, user="user:me", topics=None, k=5)` | Items for `user`, scoped to `topics` when given, ranked by topic score plus user score. |
| `modulate(space, [{"entity", "attention"}])` | Turn an entity down (`0.05`) or up (`2`). The change fades over the next events. `1.0` removes it. |
| `pathways(space, start, k=5, mode="balanced")` | Paths of several steps from `start`, such as `user:me → topic:strollers → product:koala`. `mode` is `fast`, `balanced` or `deep`. |
| `delete(space)` | Delete a space and everything in it. |

Errors are `caudal.CaudalError`. Its subclasses are `InvalidInput` (a bad call, also a `ValueError`), `Unreachable` and `Unauthorized`.

## Embedded or server

| | `caudal.connect()` | `caudal.connect("http://localhost:8080", api_key)` |
|---|---|---|
| Memory lives in | A SQLite file on this machine | PostgreSQL, behind the server |
| Shared between | Processes on this machine (it's safe to write from several at once) | Every app that can reach the server |
| How fast scores fade | One `CAUDAL_HALF_LIFE` for the file | Per space: `PUT /spaces/{id}/settings` |
| Time | When the event arrives | When it arrives, or the event's own timestamp |

`connect()` reads these settings from the environment when you don't pass them:

| Variable | Default | What it does |
|---|---|---|
| `CAUDAL_URL` | none | A Caudal server. If it's set, `connect()` uses that server and not the file. |
| `CAUDAL_API_KEY` | none | The server's API key |
| `CAUDAL_DB` | `~/.caudal/caudal.db` | Embedded mode: the database file. `connect(db=...)` also sets it. |
| `CAUDAL_HALF_LIFE` | 13.5 minutes | Embedded mode: how fast scores fade, such as `2m` for a chat or `1d` for a long project |

The [MCP server](https://pypi.org/project/caudal-mcp/) and the Claude Code plugin use this package and the same file, so a Python app can read what your coding agent recorded.

## More

- [How Caudal works and why](https://github.com/caudal-labs/caudal#readme)
- [Configuration guide](https://github.com/caudal-labs/caudal/blob/main/docs/configuration.md)
- [Changelog](https://github.com/caudal-labs/caudal/blob/main/CHANGELOG.md)

## Release

Bump the version in `pyproject.toml`, add it to `CHANGELOG.md`, merge, then push a tag `python-v<version>`. The `Publish Python package` workflow tests the package and uploads it to PyPI. Publish it before any caudal-mcp release that needs the new version.

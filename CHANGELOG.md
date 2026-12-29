# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- `minScore` on `GET /focus` and `GET /next`, and `min_score` on `next()` and
  `focus()` in the Python package, on both `Store` and `Server`: leaves out items
  that score below it (#13)
- `caudal` 0.3.0 on PyPI, with
  `recall(space, user="user:me", topics=None, k=5)` on both
  `Store` and `Server`: a topic's items ranked by the topic's score plus the user's
  own score, so a stated choice wins a tie. Built only on `next()`. The LangGraph
  example uses it (#51, thanks @techkayacodes)
- `examples/langgraph`: a LangGraph chat agent that uses Caudal, embedded, to choose
  which turns go into the prompt, with offline tests run in CI
- `caudal` 0.2.0 on PyPI, the Python package (`python/`), with no dependencies:
  `caudal.connect()` runs Caudal in your process on a SQLite file, and
  `caudal.connect(url, api_key)` uses a server, with the same calls (`events`,
  `next`, `focus`, `modulate`, `pathways`, `delete`) and the same answers
- Embedded mode for the MCP server and the Claude Code hooks: with no `CAUDAL_URL`
  they keep the memory in `~/.caudal/caudal.db` (`CAUDAL_DB`), so `uvx caudal-mcp`
  works with no server. The engine is a Python port of the core engine,
  `python/src/caudal/engine.py`, standard library only
- `conformance/`: test cases both engines must pass, run by `ConformanceTest` in
  Java and `test_engine.py` in Python
- `AGENTS.md`: how to keep the two engines in step

- caudal-mcp 0.3.0: a `recall` tool, the item the user means within a topic, with
  the user's own choice counted, built on `caudal` 0.3.0's `recall()`. The
  instructions send the agent to it when the user refers back ("the one I liked")

### Changed
- caudal-mcp 0.2.0: without `CAUDAL_URL` it no longer calls
  `http://localhost:8080` but uses the embedded memory. If you run a server on
  that address, set `CAUDAL_URL=http://localhost:8080`
- `caudal-mcp` accepts `caudal` 0.3 in this repository (`<0.4`); the published
  caudal-mcp 0.2.1 keeps using `caudal` 0.2
- caudal-mcp 0.2.1: built on the `caudal` package instead of its own copy of the
  engine and its own HTTP client; it no longer needs httpx. The hooks use the
  package too

## [0.2.0] - 2026-12-14

### Added
- Per-space half-life: `GET` and `PUT /api/v1/spaces/{id}/settings` with
  `{"halfLifeSeconds": 120}`, saved in the database and kept across restarts, so
  one server can hold chat spaces that forget in minutes next to project spaces
  that keep things for days (#36)
- `caudal.half-life` (`CAUDAL_HALF_LIFE`, such as `2m`): the server's default
  decay as a time instead of a rate per bucket (#36)
- Opt-in event-time decay: with `caudal.decay-clock=event`
  (`CAUDAL_DECAY_CLOCK`), events decay from their own `timestamp`, for replaying
  or backfilling history (#30)
- `GET /api/v1/spaces`: every active space with entity, edge and event counts (#28)
- `DELETE /api/v1/spaces/{id}`: delete a space, its event log, snapshots and
  settings (#26)
- MCP server, `caudal-mcp` on PyPI and in the MCP Registry as
  `io.github.caudal-labs/caudal-mcp`: tools `remember`, `what_matters`, `forget`
  and `paths` for Claude Code, Claude Desktop, Cursor and any MCP client (#33, #35)
- Claude Code plugin hooks: record the files Claude edits and reads and the
  commands that fail, and add "what matters now" to each session and prompt (#34)
- Benchmark in `benchmark/`: with 6 lines of context chosen by Caudal, Claude
  Sonnet 5.5 finds the item the user means in 87% of 300 test conversations,
  against 50% with the last 6 messages (#31)
- Client examples in Python, TypeScript, Java, Scala and curl (#29)
- Configuration guide, `docs/configuration.md`, and `llms.txt` (#32, #37)

### Fixed
- Recovery replayed logged events at restart time, so every event logged since
  the last snapshot came back at full strength after a restart. Events are now
  replayed in the time bucket they arrived in (#30)

### Changed
- `docker/docker-compose.yml` takes `CAUDAL_API_KEY` and `CAUDAL_HALF_LIFE` from
  the environment (#37)
- New database table `space_settings` (Flyway migration V3), created on start

## [0.1.0] - 2026-03-12

### Added
- Attention modulation: top-down control to suppress or amplify entity relevance
  - Embedded in POST /events via optional `modulations` field (zero extra latency)
  - Standalone POST /modulate endpoint
  - Event-count-based decay (half-life model)
  - Affects focus, next, and pathways queries
  - Persisted in snapshots for recovery
- Core memory engine with decay, reinforcement, ranking, and pruning
- REST API: POST /events, GET /focus, GET /next, POST /pathways
- API key authentication (Bearer/Token)
- PostgreSQL persistence: WAL + snapshots with Flyway migrations
- Automatic snapshot scheduling and retention
- Recovery on startup (snapshot + WAL replay)
- Micrometer metrics and Actuator health endpoints
- Docker support with docker-compose
- GitHub Actions CI pipeline

[Unreleased]: https://github.com/caudal-labs/caudal/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/caudal-labs/caudal/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/caudal-labs/caudal/releases/tag/v0.1.0

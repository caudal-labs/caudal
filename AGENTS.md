# Working on Caudal

Instructions for AI coding agents (and people) changing this repository.

## Layout

| Folder | What it is |
|---|---|
| `core-engine/` | The memory engine in Java: decay, reinforcement, ranking, modulation, pathways, pruning. No Spring. |
| `server/` | The Spring Boot server: REST API (contract first, `server/src/main/resources/openapi/caudal-api.yaml`), PostgreSQL persistence, auth. |
| `python/` | `caudal` on PyPI, no dependencies: `src/caudal/engine.py`, **the same engine in Python** with SQLite storage (`Store`), `server.py`, a client for the server with the same calls (`Server`), and `connect()`, which picks one. |
| `mcp-server/` | `caudal-mcp` on PyPI: the MCP server, built on the `caudal` package. |
| `hooks/` | Claude Code hooks, standard library only. They import the `caudal` package from `python/src` in the plugin checkout. |
| `conformance/` | Test cases both engines must pass. |
| `benchmark/` | The answer-quality benchmark against a running server. |
| `docs/`, `README.md`, `llms.txt`, `skills/` | Documentation. |

## Rule: the two engines stay in step

The engine exists twice: `core-engine/src/main/java/io/caudal/core/MemoryEngine.java` (with `SpaceState`, `Modulation`, `SpaceConfig`) and `python/src/caudal/engine.py`. A user can switch between the server and embedded mode, so both must give the same scores and the same order for the same events.

When you change how scores are computed, ranked, decayed, pruned or modulated, or change a default (decay per bucket, bucket size, minimum score, maximum edges, pathway modes):

1. Make the same change in both engines, in the same pull request.
2. Add or change a case in `conformance/cases.in.json` that shows the new behaviour.
3. Run `uv run --project python python conformance/fill_expected.py` to write the answers into `conformance/engine-cases.json`. Read the new answers and check them by hand: they are computed by the Python engine.
4. Run both test suites. `ConformanceTest` (Java) and `python/tests/test_engine.py` read the same file; both must pass.

Never edit `engine-cases.json` by hand to make one side pass.

Things that are deliberately not in the embedded engine: the event-time decay clock, per-space settings, the event log and snapshots. If you add one to the server, say in the pull request whether embedded mode needs it.

## Rule: the local database stays readable

The hooks run from the plugin checkout, while the MCP server runs from the PyPI release, so two versions of `engine.py` can open the same `~/.caudal/caudal.db`. Only add tables or columns with defaults; never rename or drop one, and never change what a stored value means.

## Changing the API

- Change `caudal-api.yaml` first; the server's interfaces are generated from it.
- Update `skills/caudal-attention/references/api-quick-ref.md`, `llms.txt` and, for a new setting, `docs/configuration.md`.
- If the Python package should have the call, add it to both `Store` (`python/src/caudal/engine.py`) and `Server` (`python/src/caudal/server.py`), with the same name, arguments and answer. If embedded mode can't do it, leave it out of both, or raise `InvalidInput` in `Store` with what to do instead.
- The MCP tools reach Caudal only through those two classes (`Memory` in `mcp-server/src/caudal_mcp/server.py`).

## Build and test

```bash
mvn -B verify                                   # Java: core, server, Testcontainers (needs Docker)
cd python && uv run pytest                      # Python package: engine, conformance, server client
cd mcp-server && uv run pytest                  # MCP server and hooks
```

Without a local JDK, run Maven in Docker:

```bash
docker run --rm -v "$PWD":/src -v caudal-m2:/root/.m2 -v /var/run/docker.sock:/var/run/docker.sock \
  -e TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal -w /src maven:3.9-eclipse-temurin-21 mvn -B verify
```

## Releases

- Server: bump the Maven version, move `[Unreleased]` in `CHANGELOG.md` to the new version, merge, then publish a GitHub release `v<version>`. CI builds and pushes `ghcr.io/caudal-labs/caudal-server:<tag>` and `:latest`.
- Python package: bump `python/pyproject.toml`, merge, then push a tag `python-v<version>`.
- MCP server: bump `mcp-server/pyproject.toml` and both versions in `mcp-server/server.json`, merge, then push a tag `mcp-v<version>`. If it needs a new `caudal` version, raise the lower bound in its dependencies and publish `caudal` first.

## Writing

Docs, error messages and tool descriptions are read by people and by agents. Use short sentences and plain words, say what to do next in every error, and give numbers from the benchmark rather than adjectives.

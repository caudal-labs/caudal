# Working on Caudal

Instructions for AI coding agents (and people) changing this repository.

## Layout

| Folder | What it is |
|---|---|
| `core-engine/` | The memory engine in Java: decay, reinforcement, ranking, modulation, pathways, pruning. No Spring. |
| `server/` | The Spring Boot server: REST API (contract first, `server/src/main/resources/openapi/caudal-api.yaml`), PostgreSQL persistence, auth. |
| `mcp-server/` | `caudal-mcp` on PyPI: the MCP server, and `src/caudal_mcp/embedded.py`, **the same engine in Python** with SQLite storage, used when no `CAUDAL_URL` is set. |
| `hooks/` | Claude Code hooks, standard library only. Without `CAUDAL_URL` they import `mcp-server/src/caudal_mcp/embedded.py`. |
| `conformance/` | Test cases both engines must pass. |
| `benchmark/` | The answer-quality benchmark against a running server. |
| `docs/`, `README.md`, `llms.txt`, `skills/` | Documentation. |

## Rule: the two engines stay in step

The engine exists twice: `core-engine/src/main/java/io/caudal/core/MemoryEngine.java` (with `SpaceState`, `Modulation`, `SpaceConfig`) and `mcp-server/src/caudal_mcp/embedded.py`. A user can switch between the server and embedded mode, so both must give the same scores and the same order for the same events.

When you change how scores are computed, ranked, decayed, pruned or modulated, or change a default (decay per bucket, bucket size, minimum score, maximum edges, pathway modes):

1. Make the same change in both engines, in the same pull request.
2. Add or change a case in `conformance/cases.in.json` that shows the new behaviour.
3. Run `uv run --project mcp-server python conformance/fill_expected.py` to write the answers into `conformance/engine-cases.json`. Read the new answers and check them by hand: they are computed by the Python engine.
4. Run both test suites. `ConformanceTest` (Java) and `test_embedded.py` (Python) read the same file; both must pass.

Never edit `engine-cases.json` by hand to make one side pass.

Things that are deliberately not in the embedded engine: the event-time decay clock, per-space settings, the event log and snapshots. If you add one to the server, say in the pull request whether embedded mode needs it.

## Rule: the local database stays readable

The hooks run from the plugin checkout, while the MCP server runs from the PyPI release, so two versions of `embedded.py` can open the same `~/.caudal/caudal.db`. Only add tables or columns with defaults; never rename or drop one, and never change what a stored value means.

## Changing the API

- Change `caudal-api.yaml` first; the server's interfaces are generated from it.
- Update `skills/caudal-attention/references/api-quick-ref.md`, `llms.txt` and, for a new setting, `docs/configuration.md`.
- If the MCP tools use the endpoint, update `Caudal` and `LocalCaudal` in `mcp-server/src/caudal_mcp/server.py` together.

## Build and test

```bash
mvn -B verify                                   # Java: core, server, Testcontainers (needs Docker)
cd mcp-server && uv run pytest                  # Python: MCP server, embedded engine, hooks
```

Without a local JDK, run Maven in Docker:

```bash
docker run --rm -v "$PWD":/src -v caudal-m2:/root/.m2 -v /var/run/docker.sock:/var/run/docker.sock \
  -e TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal -w /src maven:3.9-eclipse-temurin-21 mvn -B verify
```

## Releases

- Server: bump the Maven version, move `[Unreleased]` in `CHANGELOG.md` to the new version, merge, then publish a GitHub release `v<version>`. CI builds and pushes `ghcr.io/caudal-labs/caudal-server:<tag>` and `:latest`.
- MCP server: bump `mcp-server/pyproject.toml` and both versions in `mcp-server/server.json`, merge, then push a tag `mcp-v<version>`.

## Writing

Docs, error messages and tool descriptions are read by people and by agents. Use short sentences and plain words, say what to do next in every error, and give numbers from the benchmark rather than adjectives.

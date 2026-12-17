# caudal-mcp

<!-- mcp-name: io.github.caudal-labs/caudal-mcp -->

[![PyPI](https://img.shields.io/pypi/v/caudal-mcp.svg)](https://pypi.org/project/caudal-mcp/) [![MCP Registry](https://img.shields.io/badge/MCP%20Registry-io.github.caudal--labs%2Fcaudal--mcp-blue.svg)](https://registry.modelcontextprotocol.io/v0/servers?search=caudal) [![Caudal MCP server on Glama](https://glama.ai/mcp/servers/caudal-labs/caudal/badges/score.svg)](https://glama.ai/mcp/servers/caudal-labs/caudal)

An [MCP](https://modelcontextprotocol.io) server that gives any agent [Caudal](https://github.com/caudal-labs/caudal)'s attention memory: Claude Code, Claude Desktop, Cursor, VS Code, or your own agent. The agent records what comes up as it works and asks what matters now, with no code to write.

| Tool | What it does |
|---|---|
| `remember` | Record that some entities came up together, now (`topic:billing`, `file:src/invoice.ts`). A stated choice counts double. |
| `what_matters` | What matters now, ranked: overall, or from one entity. |
| `recall` | The item the user means within a topic ("which stroller did I like?" asks with `topic:stroller`). The topic's link and the user's own both count, so the user's choice comes first. |
| `forget` | Turn entities down without deleting them ("forget the cars"); `undo` brings them back. |
| `paths` | Multi-step paths from an entity, to suggest a next step or explain why something matters. |

The server also sends the agent instructions on when to call each tool, so most agents use it without a prompt from you.

## Add it to your agent

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), which runs the server with `uvx`. Nothing else: by default Caudal runs inside the MCP server and saves to `~/.caudal/caudal.db`, so there is no server to start.

**Claude Code**

```bash
claude mcp add caudal -- uvx caudal-mcp
```

**Claude Desktop, Cursor, VS Code and others**: add this to the client's MCP configuration (`claude_desktop_config.json`, `.cursor/mcp.json`, `.mcp.json`):

```json
{
  "mcpServers": {
    "caudal": { "command": "uvx", "args": ["caudal-mcp"] }
  }
}
```

In Claude Code, the [Caudal plugin](../README.md#integrations) installs this server together with hooks that record edits, reads and failed commands automatically. The hooks write to the same local file.

## Embedded or server

| | Embedded (default) | A Caudal server |
|---|---|---|
| Set up | Nothing | Run the [Docker setup](../README.md#quickstart), then set `CAUDAL_URL` and `CAUDAL_API_KEY` |
| Memory lives in | `~/.caudal/caudal.db` on this machine | PostgreSQL, behind the server |
| Shared between | The agents and hooks on this machine | Every agent and machine that can reach the server |
| Per-space half-life | No, one `CAUDAL_HALF_LIFE` for all | Yes, `PUT /spaces/{id}/settings` |

Both give the same scores: the embedded engine, the [`caudal`](../python/README.md) Python package, is a port of the server's engine, and the same test cases run against both ([conformance/](../conformance)). To move to a server later, set `CAUDAL_URL`; the local file stays where it is.

## Settings

| Variable | Default | What it does |
|---|---|---|
| `CAUDAL_URL` | none | A Caudal server, such as `http://localhost:8080`. When set, the embedded memory is not used |
| `CAUDAL_API_KEY` | none | The server's API key |
| `CAUDAL_DB` | `~/.caudal/caudal.db` | Embedded mode: the database file |
| `CAUDAL_HALF_LIFE` | 13.5 minutes | Embedded mode: how fast scores fade, such as `2m` for chat or `1d` for a long project |
| `CAUDAL_SPACE` | `project:<working folder>` | Which memory to use. The default gives each project its own. Every tool also takes a `space` argument. |
| `CAUDAL_ACTOR` | `user:me` | The node that stands for the user or session |

## A session with Claude Code

What Claude Code (Haiku model) called with this server, for four messages: two about strollers, one about a test file, then "which stroller did I like?":

```text
remember      ["topic:strollers", "product:koala-trek", "product:brisa-duo"]  strength 1
remember      ["topic:strollers", "product:koala-trek"]                       strength 2
remember      ["file:tests/test_payments.py"]                                 strength 1
what_matters  about "topic:strollers"  ->  koala-trek 3.0, brisa-duo 1.0
answer        "You liked the Koala Trek best."
```

This session was recorded with caudal-mcp 0.2.1. Since 0.3.0 the instructions send the agent to `recall` for a question like the last one.

## Release

Bump the version in `pyproject.toml` and in both places in `server.json`, add it to `CHANGELOG.md`, merge, then push a tag `mcp-v<version>`. The `Publish MCP server` workflow tests it, uploads it to PyPI and updates the MCP Registry. If it needs a new version of the `caudal` package, publish that first (see [python/README.md](../python/README.md#release)); the workflow stops if PyPI doesn't have it.

## Development

```bash
uv run pytest                                              # tests, embedded and with a fake server
CAUDAL_TEST_URL=http://localhost:8080 CAUDAL_TEST_KEY=changeme uv run pytest   # plus a live round trip
```

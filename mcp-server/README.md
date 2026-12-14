# caudal-mcp

<!-- mcp-name: io.github.caudal-labs/caudal-mcp -->

An [MCP](https://modelcontextprotocol.io) server that gives any agent [Caudal](https://github.com/caudal-labs/caudal)'s attention memory: Claude Code, Claude Desktop, Cursor, VS Code, or your own agent. The agent records what comes up as it works and asks what matters now, with no code to write.

| Tool | What it does |
|---|---|
| `remember` | Record that some entities came up together, now (`topic:billing`, `file:src/invoice.ts`). A stated choice counts double. |
| `what_matters` | What matters now, ranked: overall, or from one entity ("which stroller did I like?" asks from `topic:stroller`). |
| `forget` | Turn entities down without deleting them ("forget the cars"); `undo` brings them back. |
| `paths` | Multi-step paths from an entity, to suggest a next step or explain why something matters. |

The server also sends the agent instructions on when to call each tool, so most agents use it without a prompt from you.

## Run Caudal

```bash
git clone https://github.com/caudal-labs/caudal && cd caudal/docker
docker compose --profile full up -d    # Caudal on http://localhost:8080, API key "changeme"
```

## Add it to your agent

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), which runs the server with `uvx`.

**Claude Code**

```bash
claude mcp add caudal -e CAUDAL_API_KEY=changeme -- \
  uvx --from "git+https://github.com/caudal-labs/caudal#subdirectory=mcp-server" caudal-mcp
```

**Claude Desktop, Cursor, VS Code and others**: add this to the client's MCP configuration (`claude_desktop_config.json`, `.cursor/mcp.json`, `.mcp.json`):

```json
{
  "mcpServers": {
    "caudal": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/caudal-labs/caudal#subdirectory=mcp-server", "caudal-mcp"],
      "env": { "CAUDAL_URL": "http://localhost:8080", "CAUDAL_API_KEY": "changeme" }
    }
  }
}
```

In Claude Code, the [Caudal plugin](../README.md#integrations) installs this server together with hooks that record edits, reads and failed commands automatically.

## Settings

| Variable | Default | What it does |
|---|---|---|
| `CAUDAL_URL` | `http://localhost:8080` | The Caudal server |
| `CAUDAL_API_KEY` | none | Its API key |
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

## Development

```bash
uv run pytest                                              # tests with a fake Caudal
CAUDAL_TEST_URL=http://localhost:8080 CAUDAL_TEST_KEY=changeme uv run pytest   # plus a live round trip
```

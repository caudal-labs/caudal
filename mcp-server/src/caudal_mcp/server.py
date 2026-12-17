"""An MCP server that gives an agent Caudal's attention memory as five tools.

  remember      record that some entities came up, now
  what_matters  what matters now, overall or from one entity
  recall        the item the user means within a topic, a stated choice first
  forget        turn entities down (or back up) without deleting their history
  paths         multi-step paths from an entity, to explain why something matters

With no settings it needs no server: Caudal runs inside this process and saves to
~/.caudal/caudal.db (embedded mode, from the caudal package on PyPI).

Settings, from the environment:
  CAUDAL_URL        a Caudal server to use instead, such as http://localhost:8080
  CAUDAL_API_KEY    its API key (default none; the Docker setup uses "changeme")
  CAUDAL_DB         embedded mode: the database file (default ~/.caudal/caudal.db)
  CAUDAL_HALF_LIFE  embedded mode: how fast scores fade, such as 2m (default 13.5 minutes)
  CAUDAL_SPACE    the memory to use (default project:<name of the working folder>)
  CAUDAL_ACTOR    the node that stands for the user or session (default user:me)
"""

from __future__ import annotations

import asyncio
import os
from itertools import permutations
from pathlib import Path
from typing import Literal

from importlib.metadata import PackageNotFoundError, version

import caudal
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

INSTRUCTIONS = """Caudal is an attention memory: it keeps a score for each entity that
grows when the entity comes up and fades with time, so it can tell you what matters now.

- Call `remember` once per message or event that names something that may matter
  later: a topic, file, bug, product or person the user names; a file you open or
  edit; a tool that fails. Pass the entities that message names, so Caudal links
  them. Use ids with a type prefix, such as topic:billing, file:src/app.ts,
  bug:login-timeout, tool:pytest, and keep them the same each time.
- When the user states a choice or a priority ("I like X best", "X is the urgent
  one"), make a separate `remember` call with only the chosen entity and its topic,
  at strength 2, not the things it was compared with. Use strength 3 for a failure
  or a request the user repeats.
- Call `what_matters` before you decide what to look at: without `about` for the
  user's overall focus, or with `about` set to any entity to see what is linked to it.
- Call `recall` when the user refers back to an item without naming it ("that bug",
  "the one I liked"): with `topics` set to the topic the message points to. It ranks
  the topic's items by the topic's link plus the user's own, so the one the user
  chose comes first.
- Call `forget` when the user drops something for good ("forget the cars"), not for
  a short change of subject.
Scores are relative: compare them with each other, not with a fixed number."""

DROP_ATTENTION = 0.05

try:
    VERSION = version("caudal-mcp")
except PackageNotFoundError:  # running from a source tree without installing
    VERSION = "0.0.0"


class CaudalError(ToolError):
    """An error whose message the agent sees, so it says what to do next."""


def settings() -> dict[str, str | None]:
    return {
        "url": (os.environ.get("CAUDAL_URL") or "").strip().rstrip("/") or None,
        "api_key": os.environ.get("CAUDAL_API_KEY") or None,
        "space": os.environ.get("CAUDAL_SPACE") or f"project:{Path.cwd().name}",
        "actor": os.environ.get("CAUDAL_ACTOR") or "user:me",
    }


class Memory:
    """Runs the calls of a caudal client (embedded Store or Server) off the event loop,
    and turns its errors into messages that tell the agent what to do next."""

    def __init__(self, client: caudal.Store | caudal.Server):
        self.client = client

    def _where(self) -> str:
        return getattr(self.client, "url", None) or str(getattr(self.client, "path", "Caudal"))

    async def _run(self, name: str, *args):
        try:
            return await asyncio.to_thread(getattr(self.client, name), *args)
        except caudal.Unreachable as e:
            raise CaudalError(
                f"Caudal is not reachable at {self._where()}. Start it with "
                "`cd docker && docker compose --profile full up -d`, or unset CAUDAL_URL to use "
                "the embedded memory, which needs no server.") from e
        except caudal.Unauthorized as e:
            raise CaudalError(f"Caudal at {self._where()} refused the API key. Set CAUDAL_API_KEY.") from e
        except (caudal.CaudalError, ValueError) as e:
            raise CaudalError(str(e)) from e
        except Exception as e:  # a locked or unwritable database file
            raise CaudalError(f"Caudal could not use {self._where()}: {e}. Set CAUDAL_DB to "
                              "another file, or CAUDAL_URL to use a Caudal server.") from e

    async def events(self, space: str, events: list[dict]) -> dict:
        return await self._run("events", space, events)

    async def modulate(self, space: str, modulations: list[dict]) -> dict:
        return await self._run("modulate", space, modulations)

    async def next(self, space: str, src: str, k: int) -> list[dict]:
        return await self._run("next", space, src, k)

    async def recall(self, space: str, user: str, topics: list[str] | None, k: int) -> list[dict]:
        return await self._run("recall", space, user, topics, k)

    async def pathways(self, space: str, start: str, k: int, mode: str) -> dict:
        return await self._run("pathways", space, start, k, mode)


def client_for(conf: dict) -> caudal.Store | caudal.Server:
    """A Caudal server when CAUDAL_URL is set; otherwise the embedded memory."""
    if conf.get("url"):
        return caudal.Server(conf["url"], conf.get("api_key"))
    return caudal.Store(conf.get("db") or None)


def clean(entities: list[str]) -> list[str]:
    """Strip blanks and duplicates, keeping the order."""
    seen: dict[str, None] = {}
    for e in entities:
        e = e.strip()
        if e:
            seen.setdefault(e, None)
    return list(seen)


def build(client: caudal.Store | caudal.Server | None = None, conf: dict | None = None) -> MCPServer:
    """The MCP server. client: a caudal.Store or caudal.Server; default from the settings."""
    conf = conf or settings()
    client = Memory(client or client_for(conf))
    actor = conf["actor"]
    server = MCPServer("caudal", instructions=INSTRUCTIONS, version=VERSION,
                       website_url="https://github.com/caudal-labs/caudal")

    def space_of(space: str | None) -> str:
        return space or conf["space"]

    @server.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False,
                                             idempotent_hint=False, open_world_hint=False))
    async def remember(entities: list[str], strength: float = 1.0, space: str | None = None) -> dict:
        """Record that these entities came up together, now. One call per message.

        entities: ids with a type prefix, such as ["topic:billing", "file:src/invoice.ts"].
        strength: 1 for a normal mention; 2 for the entity the user chooses or
            prioritises (call it alone, with its topic); 3 for a failure or a
            repeated request; 0.5 for something only you mention.
        space: the memory to write to; leave empty for this project's memory.
        """
        ids = clean(entities)
        if not ids:
            raise CaudalError("Pass at least one entity id.")
        if not 0 < strength <= 10:
            raise CaudalError("strength must be above 0 and at most 10.")
        events = [{"src": actor, "dst": e, "intensity": strength, "type": "mention"} for e in ids]
        events += [{"src": a, "dst": b, "intensity": strength, "type": "co-mention"}
                   for a, b in permutations(ids, 2)]
        await client.events(space_of(space), events)
        return {"space": space_of(space), "remembered": ids, "strength": strength}

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    async def what_matters(about: str | None = None, k: int = 5, space: str | None = None) -> dict:
        """What matters now, ranked by score (higher is more relevant now).

        about: an entity, such as "topic:stroller", to rank what is linked to it now
            (use the topic the user's message points to); leave empty for the
            user's overall focus.
        k: how many entities to return (1 to 50).
        """
        k = max(1, min(int(k), 50))
        src = about.strip() if about and about.strip() else actor
        items = await client.next(space_of(space), src, k)
        return {"space": space_of(space), "about": src,
                "items": [{"id": i["id"], "score": round(i["score"], 4)} for i in items]}

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    async def recall(topics: list[str] | None = None, k: int = 5, space: str | None = None) -> dict:
        """The items the user means now within a topic, ranked by score (higher is more
        relevant now). Use it when the user refers back without naming the item ("the one
        I liked", "that bug"). Each item scores its topic's link plus the user's own, so
        the one the user chose comes first, even if they chose it in another context.

        topics: the topics the user's message points to, such as ["topic:stroller"];
            leave empty for the items the user is on overall.
        k: how many items to return (1 to 50).
        """
        k = max(1, min(int(k), 50))
        ids = clean(topics or [])
        items = await client.recall(space_of(space), actor, ids or None, k)
        return {"space": space_of(space), "user": actor, "topics": ids,
                "items": [{"id": i["id"], "score": round(i["score"], 4)} for i in items]}

    @server.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False,
                                             idempotent_hint=True, open_world_hint=False))
    async def forget(entities: list[str], undo: bool = False, space: str | None = None) -> dict:
        """Turn entities down so they stop showing up, without deleting their history.

        Use when the user drops something ("forget the cars"). undo=true brings them back.
        """
        ids = clean(entities)
        if not ids:
            raise CaudalError("Pass at least one entity id.")
        attention = 1.0 if undo else DROP_ATTENTION
        await client.modulate(space_of(space), [{"entity": e, "attention": attention} for e in ids])
        return {"space": space_of(space), "entities": ids, "attention": attention}

    @server.tool(annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    async def paths(start: str | None = None, k: int = 5,
                    mode: Literal["fast", "balanced", "deep"] = "balanced",
                    space: str | None = None) -> dict:
        """Multi-step paths from an entity through what is linked now, such as
        user:me -> topic:cars -> brand:toyota. Use it to suggest a next step or explain
        why something matters. start: leave empty to start from the user."""
        k = max(1, min(int(k), 20))
        src = start.strip() if start and start.strip() else actor
        return await client.pathways(space_of(space), src, k, mode)

    return server


def main() -> None:
    build().run("stdio")


if __name__ == "__main__":
    main()

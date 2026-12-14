"""An MCP server that gives an agent Caudal's attention memory as four tools.

  remember      record that some entities came up, now
  what_matters  what matters now, overall or from one entity
  forget        turn entities down (or back up) without deleting their history
  paths         multi-step paths from an entity, to explain why something matters

With no settings it needs no server: Caudal runs inside this process and saves to
~/.caudal/caudal.db (embedded mode, see embedded.py).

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
from typing import Any, Literal

import logging
from importlib.metadata import PackageNotFoundError, version

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from caudal_mcp.embedded import Store, default_db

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
- Call `what_matters` before you decide what to look at, and when the user refers
  back ("that bug", "the one I liked"): with `about` set to the topic the message
  points to, or without it for the user's overall focus.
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


class Caudal:
    """The few calls the tools need, with errors an agent can act on."""

    def __init__(self, url: str, api_key: str | None, transport: httpx.AsyncBaseTransport | None = None):
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.url = url
        self.http = httpx.AsyncClient(base_url=f"{url}/api/v1", headers=headers,
                                      timeout=10.0, transport=transport)

    async def _send(self, method: str, path: str, **kw: Any) -> dict:
        try:
            r = await self.http.request(method, path, **kw)
        except httpx.HTTPError as e:
            raise CaudalError(
                f"Caudal is not reachable at {self.url} ({e.__class__.__name__}). Start it with "
                "`cd docker && docker compose --profile full up -d`, or unset CAUDAL_URL to use "
                "the embedded memory, which needs no server.") from e
        if r.status_code in (401, 403):
            raise CaudalError(f"Caudal at {self.url} refused the API key. Set CAUDAL_API_KEY.")
        if r.status_code >= 400:
            raise CaudalError(f"Caudal returned {r.status_code} for {method} {path}: {r.text[:300]}")
        return r.json()

    async def events(self, space: str, events: list[dict], modulations: list[dict] | None = None) -> dict:
        body: dict = {"space": space, "events": events}
        if modulations:
            body["modulations"] = modulations
        return await self._send("POST", "/events", json=body)

    async def modulate(self, space: str, modulations: list[dict]) -> dict:
        return await self._send("POST", "/modulate", json={"space": space, "modulations": modulations})

    async def next(self, space: str, src: str, k: int) -> list[dict]:
        return (await self._send("GET", "/next", params={"space": space, "src": src, "k": k}))["items"]

    async def pathways(self, space: str, start: str, k: int, mode: str) -> dict:
        return await self._send("POST", "/pathways", json={"space": space, "start": start, "k": k, "mode": mode})


class LocalCaudal:
    """The same calls as Caudal, answered by the embedded engine in a local SQLite file."""

    def __init__(self, store: Store | None = None):
        self.store = store or Store()

    async def _run(self, fn, *args):
        try:
            return await asyncio.to_thread(fn, *args)
        except ValueError as e:
            raise CaudalError(str(e)) from e
        except Exception as e:  # a locked or unwritable database file
            raise CaudalError(f"Caudal could not use {self.store.path}: {e}. Set CAUDAL_DB to "
                              "another file, or CAUDAL_URL to use a Caudal server.") from e

    async def events(self, space: str, events: list[dict], modulations: list[dict] | None = None) -> dict:
        return await self._run(self.store.events, space, events, modulations)

    async def modulate(self, space: str, modulations: list[dict]) -> dict:
        return await self._run(self.store.modulate, space, modulations)

    async def next(self, space: str, src: str, k: int) -> list[dict]:
        return await self._run(self.store.next, space, src, k)

    async def pathways(self, space: str, start: str, k: int, mode: str) -> dict:
        return await self._run(self.store.pathways, space, start, k, mode)


def client_for(conf: dict) -> Caudal | LocalCaudal:
    """A Caudal server when CAUDAL_URL is set; otherwise the embedded memory."""
    if conf.get("url"):
        return Caudal(conf["url"], conf.get("api_key"))
    return LocalCaudal(Store(conf.get("db") or default_db()))


def clean(entities: list[str]) -> list[str]:
    """Strip blanks and duplicates, keeping the order."""
    seen: dict[str, None] = {}
    for e in entities:
        e = e.strip()
        if e:
            seen.setdefault(e, None)
    return list(seen)


def build(caudal: Caudal | None = None, conf: dict | None = None) -> MCPServer:
    conf = conf or settings()
    client = caudal or client_for(conf)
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
    logging.getLogger("httpx").setLevel(logging.WARNING)  # no line per request on stderr
    build().run("stdio")


if __name__ == "__main__":
    main()

"""Caudal: attention memory for AI agents. It tells an agent what matters right now.

    import caudal

    mem = caudal.connect()        # embedded: a local SQLite file, no server
    mem.events("chat", [{"src": "user:me", "dst": "topic:strollers"}])
    mem.next("chat", "user:me")   # [{"id": "topic:strollers", "score": 1.0}]

The same calls work against a Caudal server: caudal.connect("http://localhost:8080", key).
"""

from __future__ import annotations

import os
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from caudal.engine import Store, default_db
from caudal.errors import CaudalError, InvalidInput, Unauthorized, Unreachable
from caudal.server import Server

try:
    __version__ = version("caudal")
except PackageNotFoundError:  # running from a source tree, as the Claude Code hooks do
    __version__ = "0.0.0"

__all__ = ["connect", "Store", "Server", "CaudalError", "InvalidInput", "Unauthorized",
           "Unreachable", "default_db", "__version__"]


def connect(url: str | None = None, api_key: str | None = None, *,
            db: str | Path | None = None, timeout: float = 10.0) -> Store | Server:
    """Open Caudal: a server if there is a URL, otherwise the embedded memory.

    url      a Caudal server, such as http://localhost:8080. Default: CAUDAL_URL.
    api_key  its API key. Default: CAUDAL_API_KEY.
    db       embedded mode only: the database file. Default: CAUDAL_DB, else
             ~/.caudal/caudal.db. Giving db always means embedded mode.
    timeout  server mode only: seconds to wait for each answer.

    Both return objects with the same calls: events, modulate, next, focus, recall,
    pathways and delete. In embedded mode, CAUDAL_HALF_LIFE (such as 2m) sets how fast
    scores fade.
    """
    if db is not None:
        if url:
            raise InvalidInput("give a url (server mode) or a db (embedded mode), not both")
        return Store(db)
    url = url if url is not None else os.environ.get("CAUDAL_URL")
    url = (url or "").strip()
    if url:
        key = api_key if api_key is not None else os.environ.get("CAUDAL_API_KEY")
        return Server(url, key or None, timeout)
    return Store()

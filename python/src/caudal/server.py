"""A client for a Caudal server, with the same calls and answers as the embedded Store.

Standard library only (urllib), so it adds no dependencies.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Iterable

from caudal._recall import recall_items
from caudal.errors import CaudalError, InvalidInput, Unauthorized, Unreachable


class Server:
    """Caudal running as a server, such as http://localhost:8080."""

    def __init__(self, url: str, api_key: str | None = None, timeout: float = 10.0):
        self.url = url.strip().rstrip("/")
        if not self.url:
            raise InvalidInput("give the Caudal server's URL, such as http://localhost:8080")
        self.api_key = api_key
        self.timeout = timeout

    def _send(self, method: str, path: str, body: dict | None = None, params: dict | None = None):
        url = f"{self.url}/api/v1{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        req.add_header("Accept", "application/json")
        if self.api_key:
            req.add_header("Authorization", f"Bearer {self.api_key}")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")[:300]
            if e.code in (401, 403):
                raise Unauthorized(f"Caudal at {self.url} refused the API key. Pass the right "
                                   "api_key, or set CAUDAL_API_KEY.") from e
            if e.code == 400:
                raise InvalidInput(f"Caudal refused {method} {path}: {text}") from e
            raise CaudalError(f"Caudal returned {e.code} for {method} {path}: {text}") from e
        except (urllib.error.URLError, OSError) as e:
            raise Unreachable(f"Caudal is not reachable at {self.url} ({e}). Start the server, or "
                              "call caudal.connect() with no URL to use the embedded memory.") from e

    def events(self, space_id: str, events: list[dict], modulations: list[dict] | None = None) -> dict:
        """Record events (src, dst, intensity, type). Returns {"accepted": n, ...}."""
        body: dict = {"space": space_id, "events": events}
        if modulations:
            body["modulations"] = modulations
        return self._send("POST", "/events", body)

    def modulate(self, space_id: str, modulations: list[dict]) -> dict:
        """Turn entities down or up: [{"entity": id, "attention": 0.05}]. 1.0 removes it."""
        return self._send("POST", "/modulate", {"space": space_id, "modulations": modulations})

    def next(self, space_id: str, src: str, k: int = 10, min_score: float = 0.0) -> list[dict]:
        """What is linked from src now, best first: [{"id": ..., "score": ...}].
        Items that score below min_score are left out."""
        params = {"space": space_id, "src": src, "k": k}
        if min_score:
            params["minScore"] = min_score
        return self._send("GET", "/next", params=params)["items"]

    def focus(self, space_id: str, k: int = 10, min_score: float = 0.0) -> list[dict]:
        """What matters most in the whole space now, best first.
        Items that score below min_score are left out."""
        params = {"space": space_id, "k": k}
        if min_score:
            params["minScore"] = min_score
        return self._send("GET", "/focus", params=params)["items"]

    def recall(self, space_id: str, user: str = "user:me",
               topics: Iterable[str] | str | None = None, k: int = 5) -> list[dict]:
        """Items for user, scoped to topics when given, ranked by topic score plus user score."""
        return recall_items(self, space_id, user=user, topics=topics, k=k)

    def pathways(self, space_id: str, start: str, k: int = 5, mode: str = "balanced",
                 seed: int | None = None) -> dict:
        """Multi-step paths from start: {"paths": [...], "topEntities": [...]}."""
        if seed is not None:
            raise InvalidInput("seed works only in embedded mode; a server picks its own")
        return self._send("POST", "/pathways", {"space": space_id, "start": start, "k": k, "mode": mode})

    def delete(self, space_id: str) -> None:
        """Delete a space and everything in it."""
        self._send("DELETE", f"/spaces/{urllib.parse.quote(space_id, safe='')}")

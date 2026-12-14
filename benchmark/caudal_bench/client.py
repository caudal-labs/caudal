"""A small HTTP client for the Caudal server."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx


class CaudalError(RuntimeError):
    pass


class Caudal:
    def __init__(self, base_url: str, api_key: str | None = None, timeout: float = 10.0):
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._http = httpx.Client(base_url=base_url.rstrip("/") + "/api/v1", headers=headers, timeout=timeout)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Caudal:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _check(self, r: httpx.Response) -> httpx.Response:
        if r.status_code >= 400:
            raise CaudalError(f"{r.request.method} {r.request.url} -> {r.status_code}: {r.text[:300]}")
        return r

    def ingest(self, space: str, events: list[dict], modulations: list[dict] | None = None) -> None:
        if not events and not modulations:
            return
        if not events:
            self._check(self._http.post("/modulate", json={"space": space, "modulations": modulations}))
            return
        body: dict = {"space": space, "events": events}
        if modulations:
            body["modulations"] = modulations
        self._check(self._http.post("/events", json=body))

    def focus(self, space: str, k: int = 1000) -> dict[str, float]:
        r = self._check(self._http.get("/focus", params={"space": space, "k": k}))
        return {item["id"]: item["score"] for item in r.json()["items"]}

    def next(self, space: str, src: str, k: int = 1000) -> dict[str, float]:
        r = self._check(self._http.get("/next", params={"space": space, "src": src, "k": k}))
        return {item["id"]: item["score"] for item in r.json()["items"]}

    def set_half_life(self, space: str, seconds: float | None) -> dict:
        """Give one space its own half-life (PUT /spaces/{id}/settings); None resets it."""
        r = self._http.put(f"/spaces/{space}/settings", json={"halfLifeSeconds": seconds})
        if r.status_code in (404, 405):
            raise CaudalError("This Caudal server has no per-space settings; rebuild it from the "
                              "current source with REBUILD=1 ./scripts/caudal-up.sh")
        return self._check(r).json()

    def delete_space(self, space: str) -> None:
        r = self._http.delete(f"/spaces/{space}")
        if r.status_code not in (200, 204, 404):
            self._check(r)

    def check_event_clock(self) -> None:
        """Fail unless the server decays from event timestamps (caudal.decay-clock: event).

        With the arrival clock a replayed session gets no decay, and every result
        would measure plain mention counts instead of Caudal.
        """
        space = "bench:clock-check"
        now = datetime.now(timezone.utc)
        old = (now - timedelta(hours=2)).isoformat().replace("+00:00", "Z")
        new = now.isoformat().replace("+00:00", "Z")
        self.delete_space(space)
        self.ingest(space, [
            {"src": "u", "dst": "old", "intensity": 5.0, "timestamp": old},
            {"src": "u", "dst": "new", "intensity": 1.0, "timestamp": new},
        ])
        scores = self.focus(space)
        self.delete_space(space)
        if not scores.get("new", 0) > scores.get("old", 0):
            raise CaudalError(
                "The Caudal server ignores event timestamps. Start it with "
                "CAUDAL_DECAY_CLOCK=event (see benchmark/README.md)."
            )

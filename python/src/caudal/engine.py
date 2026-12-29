"""Caudal's memory engine in Python, saved to a local SQLite file: Caudal with no server.

This is a port of the Java core engine (core-engine/src/main/java/io/caudal/core/
MemoryEngine.java). The two must give the same scores: the shared cases in
conformance/engine-cases.json run against both. Change one, change the other, and
add a case (see AGENTS.md).

Standard library only, so the Claude Code hooks can import it without an install.
Use it through caudal.connect() or caudal.Store; the functions here are its insides.
Every call opens the database, reads the space, applies the change and writes it back
in one transaction, so the MCP server and the hooks can use the same file at once.
Spaces are small (decay drops old edges), so reading one is fast.

Differences from the server, by design: time is always the arrival time (no event-time
clock), only the calls caudal.Server also has (events, modulate, next, focus, recall,
pathways, delete), and no per-space settings: the half-life comes from CAUDAL_HALF_LIFE.
"""

from __future__ import annotations

import math
import os
import random
import re
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from caudal._recall import recall_items
from caudal.errors import InvalidInput

BUCKET_SECONDS = 30
DEFAULT_DECAY_PER_BUCKET = 0.0253  # halves a score in about 13.5 minutes, as on the server
MIN_SCORE_TO_KEEP = 1e-6
MAX_EDGES = 100_000
NEUTRAL_EPSILON = 0.001
PATHWAY_MODES = {"fast": (50, 4), "balanced": (200, 6), "deep": (500, 10)}  # ants, max steps


# --- Engine: the same rules as MemoryEngine.java -------------------------------------

@dataclass
class Config:
    decay_per_bucket: float = DEFAULT_DECAY_PER_BUCKET
    min_score_to_keep: float = MIN_SCORE_TO_KEEP
    max_edges: int = MAX_EDGES
    deposit_scale: float = 1.0
    alpha: float = 1.0


@dataclass
class Edge:
    src: str
    dst: str
    score: float
    last_bucket: int
    raw_count: int = 0


@dataclass
class Mod:
    entity: str
    attention: float
    decay: int
    applied_at: int

    def effective(self, event_count: int) -> float:
        if self.decay <= 0:
            return self.attention
        delta = event_count - self.applied_at
        if delta <= 0:
            return self.attention
        return 1.0 + (self.attention - 1.0) * math.pow(0.5, delta / self.decay)

    def is_neutral(self, event_count: int) -> bool:
        return abs(self.effective(event_count) - 1.0) < NEUTRAL_EPSILON


@dataclass
class Space:
    """One space in memory. Remembers which edges changed, so only those are saved."""
    config: Config
    edges: dict[tuple[str, str], Edge] = field(default_factory=dict)
    mods: dict[str, Mod] = field(default_factory=dict)
    event_counter: int = 0
    changed: set = field(default_factory=set)
    removed: set = field(default_factory=set)

    def outgoing(self, src: str) -> list[Edge]:
        return [e for e in self.edges.values() if e.src == src]

    def remove(self, key: tuple[str, str]) -> None:
        if self.edges.pop(key, None) is not None:
            self.changed.discard(key)
            self.removed.add(key)


def decayed(edge: Edge, bucket: int, decay_per_bucket: float) -> float:
    delta = bucket - edge.last_bucket
    if delta <= 0:
        return edge.score
    return edge.score * math.pow(1.0 - decay_per_bucket, delta)


def attention(space: Space, entity: str) -> float:
    mod = space.mods.get(entity)
    return 1.0 if mod is None else mod.effective(space.event_counter)


def apply_events(space: Space, events: Iterable[dict]) -> int:
    """Apply events, each a dict with src, dst, intensity and bucket. An event older than
    its edge's last update is added already decayed, so arrival order does not matter."""
    cfg = space.config
    latest = None
    n = 0
    for ev in events:
        bucket = int(ev["bucket"])
        latest = bucket if latest is None else max(latest, bucket)
        key = (ev["src"], ev["dst"])
        edge = space.edges.get(key)
        if edge is None:
            edge = space.edges[key] = Edge(key[0], key[1], 0.0, bucket)
            space.removed.discard(key)
        deposit = float(ev["intensity"]) * cfg.deposit_scale
        if bucket >= edge.last_bucket:
            edge.score = decayed(edge, bucket, cfg.decay_per_bucket) + deposit
            edge.last_bucket = bucket
        else:
            edge.score += deposit * math.pow(1.0 - cfg.decay_per_bucket, edge.last_bucket - bucket)
        edge.raw_count += 1
        space.changed.add(key)
        n += 1
    if n == 0:
        return 0
    prune(space, latest)
    space.event_counter += n
    for entity in [e for e, m in space.mods.items() if m.is_neutral(space.event_counter)]:
        del space.mods[entity]
    return n


def prune(space: Space, bucket: int) -> None:
    cfg = space.config
    for key in [k for k, e in space.edges.items() if decayed(e, bucket, cfg.decay_per_bucket) < cfg.min_score_to_keep]:
        space.remove(key)
    extra = len(space.edges) - cfg.max_edges
    if extra > 0:
        weakest = sorted(space.edges.items(), key=lambda kv: decayed(kv[1], bucket, cfg.decay_per_bucket))
        for key, _ in weakest[:extra]:
            space.remove(key)


def apply_modulations(space: Space, mods: Iterable[dict]) -> int:
    n = 0
    for m in mods:
        entity, att = m["entity"], float(m["attention"])
        if att < 0:
            raise InvalidInput("attention must be 0 or more")
        if abs(att - 1.0) < 1e-9:
            space.mods.pop(entity, None)
        else:
            space.mods[entity] = Mod(entity, att, max(int(m.get("decay") or 0), 0), space.event_counter)
        n += 1
    return n


def at_least(items: list[dict], min_score: float) -> list[dict]:
    """The items that score min_score or more. Run after the top k: the items are
    sorted by score, so filtering before or after gives the same answer."""
    return [i for i in items if i["score"] >= min_score]


def ranked(scores: Iterable[tuple[str, float]], k: int) -> list[dict]:
    """Highest score first, ties by id, as FocusItem.compareTo sorts."""
    items = sorted(((i, s) for i, s in scores if s > 0), key=lambda t: (-t[1], t[0]))
    return [{"id": i, "score": s} for i, s in items[:k]]


def focus(space: Space, k: int, bucket: int) -> list[dict]:
    totals: dict[str, float] = {}
    for e in space.edges.values():
        d = decayed(e, bucket, space.config.decay_per_bucket)
        totals[e.src] = totals.get(e.src, 0.0) + d
        totals[e.dst] = totals.get(e.dst, 0.0) + d
    return ranked(((n, s * attention(space, n)) for n, s in totals.items()), k)


def next_hops(space: Space, src: str, k: int, bucket: int) -> list[dict]:
    return ranked(((e.dst, decayed(e, bucket, space.config.decay_per_bucket) * attention(space, e.dst))
                   for e in space.outgoing(src)), k)


def pathways(space: Space, start: str, ants: int, max_steps: int, k: int, bucket: int,
             rng: random.Random | None = None) -> dict:
    """Random walks that pick each step in proportion to (score x attention) ** alpha."""
    rng = rng or random.Random()
    out: dict[str, list[Edge]] = {}
    for e in space.edges.values():
        out.setdefault(e.src, []).append(e)
    path_counts: dict[tuple[str, ...], int] = {}
    entity_counts: dict[str, int] = {}
    for _ in range(ants):
        path, current = [start], start
        for _ in range(max_steps):
            edges = out.get(current, [])
            weights = [max(decayed(e, bucket, space.config.decay_per_bucket) * attention(space, e.dst), 0.0)
                       ** space.config.alpha for e in edges]
            total = sum(weights)
            if total <= 0:
                break
            r, cumulative, chosen = rng.random() * total, 0.0, 0
            for i, w in enumerate(weights):
                cumulative += w
                if r <= cumulative:
                    chosen = i
                    break
            current = edges[chosen].dst
            path.append(current)
            entity_counts[current] = entity_counts.get(current, 0) + 1
        path_counts[tuple(path)] = path_counts.get(tuple(path), 0) + 1
    paths = sorted(path_counts.items(), key=lambda kv: -kv[1])[:k]
    return {"paths": [{"nodes": list(p), "score": c / ants} for p, c in paths],
            "topEntities": ranked(((e, c / ants) for e, c in entity_counts.items()), k)}


# --- Settings -------------------------------------------------------------------------

def default_db() -> Path:
    return Path(os.environ.get("CAUDAL_DB") or Path.home() / ".caudal" / "caudal.db").expanduser()


_DURATION = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(ms|s|m|h|d)?\s*$")
_UNIT_SECONDS = {"ms": 0.001, "s": 1, "m": 60, "h": 3600, "d": 86400}


def parse_duration(text: str) -> float:
    """Seconds from "90s", "2m", "1h" or "1d"; a bare number counts as seconds."""
    m = _DURATION.match(text or "")
    if not m:
        raise ValueError(f"not a duration: {text!r}; use a number and a unit, such as 2m or 90s")
    seconds = float(m.group(1)) * _UNIT_SECONDS[m.group(2) or "s"]
    if seconds <= 0:
        raise ValueError("a half-life must be more than 0")
    return seconds


def decay_for_half_life(half_life_seconds: float, bucket_seconds: int = BUCKET_SECONDS) -> float:
    return 1.0 - math.pow(0.5, bucket_seconds / half_life_seconds)


def config_from_env() -> Config:
    half_life = os.environ.get("CAUDAL_HALF_LIFE")
    if half_life and half_life.strip():
        return Config(decay_per_bucket=decay_for_half_life(parse_duration(half_life)))
    return Config()


# --- Storage --------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS spaces (
  space_id TEXT PRIMARY KEY,
  event_counter INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS edges (
  space_id TEXT NOT NULL, src TEXT NOT NULL, dst TEXT NOT NULL,
  score REAL NOT NULL, last_bucket INTEGER NOT NULL, raw_count INTEGER NOT NULL,
  PRIMARY KEY (space_id, src, dst)
);
CREATE TABLE IF NOT EXISTS modulations (
  space_id TEXT NOT NULL, entity TEXT NOT NULL,
  attention REAL NOT NULL, decay INTEGER NOT NULL, applied_at INTEGER NOT NULL,
  PRIMARY KEY (space_id, entity)
);
"""


class Store:
    """Caudal on a local SQLite file, with the same calls and answers as the HTTP API."""

    def __init__(self, path: str | Path | None = None, config: Config | None = None,
                 clock: Callable[[], float] = time.time, bucket_seconds: int = BUCKET_SECONDS):
        self.path = Path(path) if path else default_db()
        self.config = config or config_from_env()
        self.clock = clock
        self.bucket_seconds = bucket_seconds
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = self._connect()
        try:
            db.executescript(SCHEMA)
        finally:
            db.close()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=5.0, isolation_level=None)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA busy_timeout=5000")
        return db

    def bucket(self) -> int:
        return int(self.clock()) // self.bucket_seconds

    def _load(self, db: sqlite3.Connection, space_id: str, src: str | None = None) -> Space:
        space = Space(self.config)
        row = db.execute("SELECT event_counter FROM spaces WHERE space_id=?", (space_id,)).fetchone()
        space.event_counter = row[0] if row else 0
        sql, args = "SELECT src, dst, score, last_bucket, raw_count FROM edges WHERE space_id=?", [space_id]
        if src is not None:
            sql, args = sql + " AND src=?", args + [src]
        for s, d, score, last, count in db.execute(sql, args):
            space.edges[(s, d)] = Edge(s, d, score, last, count)
        for e, a, dec, at in db.execute(
                "SELECT entity, attention, decay, applied_at FROM modulations WHERE space_id=?", (space_id,)):
            space.mods[e] = Mod(e, a, dec, at)
        return space

    def _save(self, db: sqlite3.Connection, space_id: str, space: Space) -> None:
        db.execute("INSERT INTO spaces(space_id, event_counter) VALUES(?, ?) "
                   "ON CONFLICT(space_id) DO UPDATE SET event_counter=excluded.event_counter",
                   (space_id, space.event_counter))
        db.executemany("DELETE FROM edges WHERE space_id=? AND src=? AND dst=?",
                       [(space_id, s, d) for s, d in space.removed])
        db.executemany("INSERT OR REPLACE INTO edges VALUES(?, ?, ?, ?, ?, ?)",
                       [(space_id, e.src, e.dst, e.score, e.last_bucket, e.raw_count)
                        for e in (space.edges[k] for k in space.changed)])
        db.execute("DELETE FROM modulations WHERE space_id=?", (space_id,))
        db.executemany("INSERT INTO modulations VALUES(?, ?, ?, ?, ?)",
                       [(space_id, m.entity, m.attention, m.decay, m.applied_at) for m in space.mods.values()])

    def _write(self, space_id: str, change: Callable[[Space], int]) -> int:
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            space = self._load(db, space_id)
            n = change(space)
            self._save(db, space_id, space)
            db.execute("COMMIT")
            return n
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def _read(self, space_id: str, src: str | None = None) -> Space:
        db = self._connect()
        try:
            return self._load(db, space_id, src)
        finally:
            db.close()

    # The public calls: the same names, arguments and answers as caudal.Server.

    def events(self, space_id: str, events: list[dict], modulations: list[dict] | None = None) -> dict:
        bucket = self.bucket()
        checked = []
        for ev in events:
            src, dst = str(ev.get("src", "")).strip(), str(ev.get("dst", "")).strip()
            intensity = float(ev.get("intensity", 1.0))
            if not src or not dst:
                raise InvalidInput("every event needs a src and a dst")
            if not intensity > 0:
                raise InvalidInput("intensity must be more than 0")
            checked.append({"src": src, "dst": dst, "intensity": intensity, "bucket": bucket})

        def change(space: Space) -> int:
            n = apply_events(space, checked)
            if modulations:
                apply_modulations(space, modulations)
            return n
        return {"accepted": self._write(space_id, change)}

    def modulate(self, space_id: str, modulations: list[dict]) -> dict:
        return {"applied": self._write(space_id, lambda space: apply_modulations(space, modulations))}

    def next(self, space_id: str, src: str, k: int = 10, min_score: float = 0.0) -> list[dict]:
        return at_least(next_hops(self._read(space_id, src), src, k, self.bucket()), min_score)

    def focus(self, space_id: str, k: int = 10, min_score: float = 0.0) -> list[dict]:
        return at_least(focus(self._read(space_id), k, self.bucket()), min_score)

    def recall(self, space_id: str, user: str = "user:me",
               topics: Iterable[str] | str | None = None, k: int = 5) -> list[dict]:
        """Items for user, scoped to topics when given, ranked by topic score plus user score."""
        return recall_items(self, space_id, user=user, topics=topics, k=k)

    def pathways(self, space_id: str, start: str, k: int = 5, mode: str = "balanced",
                 seed: int | None = None) -> dict:
        ants, steps = PATHWAY_MODES.get(mode, PATHWAY_MODES["balanced"])
        return pathways(self._read(space_id), start, ants, steps, k, self.bucket(),
                        random.Random(seed) if seed is not None else None)

    def delete(self, space_id: str) -> None:
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            for table in ("edges", "modulations", "spaces"):
                db.execute(f"DELETE FROM {table} WHERE space_id=?", (space_id,))
            db.execute("COMMIT")
        finally:
            db.close()

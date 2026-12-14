"""Turn chat turns into Caudal events.

The rule is the same whether the entities come from the oracle labels or from an
LLM that reads the turn:

- The user gets an edge to every entity the turn mentions. A user turn deposits
  intensity 1.0, an assistant turn 0.5, because what the user says shows intent more
  than what the assistant answers. A turn where the user states a decision ("let's
  go with X") has emphasis 2.0, which doubles its intensity.
- Entities mentioned in the same turn get an edge in both directions with the same
  intensity. These edges are what lets /next go from a topic to its items.
- When the user drops entities ("forget the strollers"), each dropped entity gets a
  modulation with attention 0.05 and no decay.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from itertools import permutations

from .model import Turn

USER_NODE = "user:me"
INTENSITY = {"user": 1.0, "assistant": 0.5}
DROP_ATTENTION = 0.05


def iso(anchor: datetime, seconds: float) -> str:
    return (anchor + timedelta(seconds=seconds)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def intensity(turn: Turn) -> float:
    return INTENSITY[turn.speaker] * turn.emphasis


def turn_events(turn: Turn, mentions: tuple[str, ...], anchor: datetime) -> list[dict]:
    weight = intensity(turn)
    ts = iso(anchor, turn.t)
    events = [
        {"src": USER_NODE, "dst": e, "type": turn.speaker, "intensity": weight, "timestamp": ts}
        for e in mentions
    ]
    events += [
        {"src": a, "dst": b, "type": "co-mention", "intensity": weight, "timestamp": ts}
        for a, b in permutations(mentions, 2)
    ]
    return events


def turn_modulations(drops: tuple[str, ...]) -> list[dict]:
    return [{"entity": e, "attention": DROP_ATTENTION} for e in drops]

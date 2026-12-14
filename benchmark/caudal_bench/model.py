"""The benchmark's data: sessions of timestamped turns, and probes with a known answer.

A session is a chat between a user and an assistant that moves between topics.
Each turn lists the entities it mentions (the oracle labels). A probe is a question
the user asks after a given turn. The question refers to one item without naming
it ("how much is it?"), and the probe records which item that is (`gold`) and the
value the right answer contains (`answer`).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

Speaker = Literal["user", "assistant"]
Kind = Literal["topic", "item"]


@dataclass(frozen=True)
class Entity:
    id: str
    name: str
    kind: Kind
    domain: str
    attrs: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Turn:
    idx: int
    speaker: Speaker
    text: str
    t: float  # seconds since the session started
    mentions: tuple[str, ...] = ()
    drops: tuple[str, ...] = ()  # entities the user says to set aside
    emphasis: float = 1.0  # 2.0 when the user states a decision ("let's go with X")


@dataclass(frozen=True)
class Probe:
    id: str
    after_turn: int  # the probe is asked right after this turn
    t: float
    text: str
    cue: tuple[str, ...]  # entities the probe text names, such as a topic
    gold: str  # the item the probe refers to
    attribute: str
    answer: str


@dataclass(frozen=True)
class Session:
    id: str
    family: str
    entities: dict[str, Entity]
    turns: tuple[Turn, ...]
    probes: tuple[Probe, ...]

    def items_seen(self, upto_turn: int) -> list[str]:
        """Item ids mentioned in turns 0..upto_turn, in order of first mention."""
        seen: dict[str, None] = {}
        for turn in self.turns[: upto_turn + 1]:
            for e in turn.mentions:
                if self.entities[e].kind == "item":
                    seen.setdefault(e, None)
        return list(seen)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "family": self.family,
            "entities": {k: asdict(v) for k, v in self.entities.items()},
            "turns": [asdict(t) for t in self.turns],
            "probes": [asdict(p) for p in self.probes],
        }

    @staticmethod
    def from_dict(d: dict) -> Session:
        return Session(
            id=d["id"],
            family=d["family"],
            entities={k: Entity(**v) for k, v in d["entities"].items()},
            turns=tuple(
                Turn(**{**t, "mentions": tuple(t.get("mentions", ())), "drops": tuple(t.get("drops", ()))})
                for t in d["turns"]
            ),
            probes=tuple(Probe(**{**p, "cue": tuple(p.get("cue", ()))}) for p in d["probes"]),
        )


def validate(session: Session, check_gold: bool = True) -> None:
    """Raise ValueError when a session breaks the rules every session must follow.

    With extracted labels the gold item may never be labelled; pass check_gold=False."""
    for i, turn in enumerate(session.turns):
        if turn.idx != i:
            raise ValueError(f"{session.id}: turn {i} has idx {turn.idx}")
        if i and turn.t < session.turns[i - 1].t:
            raise ValueError(f"{session.id}: turn {i} is earlier than turn {i - 1}")
        for e in (*turn.mentions, *turn.drops):
            if e not in session.entities:
                raise ValueError(f"{session.id}: turn {i} mentions unknown entity {e}")
    for p in session.probes:
        if not 0 <= p.after_turn < len(session.turns):
            raise ValueError(f"{session.id}/{p.id}: after_turn out of range")
        if p.t < session.turns[p.after_turn].t:
            raise ValueError(f"{session.id}/{p.id}: probe is earlier than its turn")
        if check_gold and p.gold not in session.items_seen(p.after_turn):
            raise ValueError(f"{session.id}/{p.id}: gold {p.gold} not mentioned before the probe")
        gold = session.entities[p.gold]
        if gold.attrs.get(p.attribute) != p.answer:
            raise ValueError(f"{session.id}/{p.id}: answer does not match {p.gold}.{p.attribute}")
        for e in p.cue:
            if e not in session.entities:
                raise ValueError(f"{session.id}/{p.id}: cue names unknown entity {e}")


def save_sessions(sessions: list[Session], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for s in sessions:
            f.write(json.dumps(s.to_dict(), sort_keys=True) + "\n")


def load_sessions(path: Path) -> list[Session]:
    if path.is_dir():
        sessions = []
        for p in sorted(path.glob("*.json")):
            sessions.append(Session.from_dict(json.loads(p.read_text())))
        return sessions
    with path.open() as f:
        return [Session.from_dict(json.loads(line)) for line in f if line.strip()]

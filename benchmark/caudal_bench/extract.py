"""Replace the oracle labels with labels Claude Haiku 5.5 extracts from the text.

Claude sees the session's entity list, the previous turn and the current turn, and
returns the entities the turn refers to. Knowing the entity list up front is a
simplification: a real integration would also have to create ids for new entities.
What this tests is the hard part: pronouns, descriptions, drops and decisions.

The output is a copy of the sessions with extracted labels and the same probes
and gold items, so the ranking and answering layers run on it unchanged.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from .llm import EXTRACT_MODEL, Claude
from .model import Session, Turn

SYSTEM = """You label chat turns for an attention memory.

"entities": every known entity the current turn refers to: by name, by a description
("the barn one", "the white one"), or by a pronoun whose meaning is clear from the
previous turn. Include a topic only when the turn's words name it or its kind of thing
("for the apartment", "a solid apartment choice"), also when the turn names an item.
Do not add a topic when the turn names only an item. Do not list entities that only
earlier turns mention.

"drops": entities the user explicitly says to forget, set aside or stop considering.
When the user drops a topic, also list every item of that topic: items share the
topic's prefix, so topic:car has items car:... A change of subject is not a drop.

"decision": true only when the user states a choice or a preference, such as
"I like X best" or "let's go with X". Always false for assistant turns."""

CUE_SYSTEM = """You read one user message and list the topics it names explicitly,
such as "going back to the cars". Do not guess topics the message does not name."""


def _catalog(session: Session) -> str:
    return "\n".join(f"- {e.id}: {e.name} ({e.kind})" for e in session.entities.values())


def _schema(ids: list[str]) -> dict:
    ref = {"type": "array", "items": {"type": "string", "enum": ids}}
    return {
        "type": "object",
        "properties": {"entities": ref, "drops": ref, "decision": {"type": "boolean"}},
        "required": ["entities", "drops", "decision"],
        "additionalProperties": False,
    }


def turn_prompt(session: Session, turn: Turn) -> str:
    prev = session.turns[turn.idx - 1] if turn.idx else None
    prev_line = f"Previous turn ({prev.speaker}): {prev.text}" if prev else "Previous turn: (none)"
    return (f"Known entities:\n{_catalog(session)}\n\n{prev_line}\n"
            f"Current turn ({turn.speaker}): {turn.text}")


def cue_prompt(session: Session, text: str) -> str:
    topics = "\n".join(f"- {e.id}: {e.name}" for e in session.entities.values() if e.kind == "topic")
    return f"Topics:\n{topics}\n\nMessage: {text}"


def _cue_schema(session: Session) -> dict:
    ids = [e.id for e in session.entities.values() if e.kind == "topic"]
    return {
        "type": "object",
        "properties": {"topics": {"type": "array", "items": {"type": "string", "enum": ids}}},
        "required": ["topics"],
        "additionalProperties": False,
    }


def extract_session(claude: Claude, session: Session, workers: int = 8) -> Session:
    ids = list(session.entities)
    schema = _schema(ids)

    def label(turn: Turn) -> Turn:
        out = claude.extract(SYSTEM, turn_prompt(session, turn), schema)
        if out.get("refused"):
            return replace(turn, mentions=(), drops=(), emphasis=1.0)
        decision = bool(out["decision"]) and turn.speaker == "user"
        return replace(
            turn,
            mentions=tuple(dict.fromkeys(e for e in out["entities"] if e in session.entities)),
            drops=tuple(e for e in out["drops"] if e in session.entities) if turn.speaker == "user" else (),
            emphasis=2.0 if decision else 1.0,
        )

    with ThreadPoolExecutor(workers) as pool:
        turns = tuple(pool.map(label, session.turns))
    probes = []
    for p in session.probes:
        out = claude.extract(CUE_SYSTEM, cue_prompt(session, p.text), _cue_schema(session))
        probes.append(replace(p, cue=tuple(out.get("topics", ()))))
    return replace(session, turns=turns, probes=tuple(probes))


def quality(oracle: list[Session], extracted: list[Session]) -> dict:
    """How well the extracted labels match the oracle labels (micro-averaged)."""
    counts = {k: [0, 0, 0] for k in ("mentions", "drops", "decisions", "cues")}  # true pos, extracted, oracle

    def add(kind, got: set, want: set):
        c = counts[kind]
        c[0] += len(got & want)
        c[1] += len(got)
        c[2] += len(want)

    for o, x in zip(oracle, extracted):
        for to, tx in zip(o.turns, x.turns):
            add("mentions", {(to.idx, e) for e in tx.mentions}, {(to.idx, e) for e in to.mentions})
            add("drops", {(to.idx, e) for e in tx.drops}, {(to.idx, e) for e in to.drops})
            add("decisions", {to.idx} if tx.emphasis > 1 else set(), {to.idx} if to.emphasis > 1 else set())
        for po, px in zip(o.probes, x.probes):
            add("cues", {(po.id, e) for e in px.cue}, {(po.id, e) for e in po.cue})
    return {
        k: {"precision": tp / got if got else 1.0, "recall": tp / want if want else 1.0, "oracle": want}
        for k, (tp, got, want) in counts.items()
    }


def estimate(sessions: list[Session]) -> list[tuple[str, int, int]]:
    """Rough token counts per call: 4 characters per token, about 150 output tokens."""
    calls = []
    for s in sessions:
        for t in s.turns:
            calls.append((EXTRACT_MODEL, (len(SYSTEM) + len(turn_prompt(s, t))) // 4 + 200, 150))
        for p in s.probes:
            calls.append((EXTRACT_MODEL, (len(CUE_SYSTEM) + len(cue_prompt(s, p.text))) // 4 + 100, 80))
    return calls

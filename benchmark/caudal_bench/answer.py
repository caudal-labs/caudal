"""The answering layer: each strategy picks a few turns as context, and Claude Sonnet
5.5 answers the probe from them. Two scores:
  item   Sonnet names the gold item as the one the probe refers to (every probe).
  value  the answer contains the gold value (only probes whose value the
         conversation states before the probe; in the others nobody can know it).

Strategies, all with the same budget of turns except `full`:
  full              every turn so far (the reference)
  last              the most recent turns
  bm25              the turns that best match the probe's words
  decayed+cue+drop  turns about the item this heuristic ranks first, plus the last 2
  caudal-user       turns about the item Caudal ranks first, plus the last 2
  ...+bm25          the same item, but among its turns pick those that best match
                    the probe's words (so the turn that states the value), plus the last 2
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .client import Caudal
from .llm import ANSWER_MODEL, Claude
from .methods import CaudalUser, DecayedCueDrop, Method, Observed, _Bm25Index
from .model import Probe, Session, Turn

SYSTEM = """You are an assistant in a chat with a user. You see some turns of the
conversation so far, in order, then the user's new message. Earlier turns may be
missing.

Reply in JSON. "item": the name of the one item the user's new message refers to,
written as it appears in the turns, or "unknown" if the turns you see do not tell
you. "answer": one short sentence that answers the message. Use only values the
turns state; if they do not state the value, say so instead of guessing."""

SCHEMA = {
    "type": "object",
    "properties": {"item": {"type": "string"}, "answer": {"type": "string"}},
    "required": ["item", "answer"],
    "additionalProperties": False,
}

STRATEGIES = ("full", "last", "bm25", "decayed+cue+drop", "caudal-user",
              "decayed+cue+drop+bm25", "caudal-user+bm25")
RECENT = 2  # ranked strategies always keep the last 2 turns


@dataclass(frozen=True)
class Job:
    session: str
    family: str
    probe: Probe
    strategy: str
    turns: tuple[Turn, ...]
    gold_name: str
    value_stated: bool  # the gold value appears in the conversation before the probe


def render(turns: tuple[Turn, ...], probe: Probe) -> str:
    lines = [f"[{t.speaker}] {t.text}" for t in turns]
    return "Conversation turns:\n" + "\n".join(lines) + f"\n\nNew message from the user: {probe.text}"


def normalize(text: str) -> str:
    return re.sub(r"[\s,]", "", text.lower())


def correct(answer: str, gold_value: str) -> bool:
    return normalize(gold_value) in normalize(answer)


def _name(text: str) -> str:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return "".join(w for w in words if w not in ("the", "a", "an"))


def same_item(said: str, gold_name: str) -> bool:
    """True when the model's item names the gold item ("Lumen" for "the Lumen offer")."""
    said_n, gold_n = _name(said), _name(gold_name)
    if not said_n or said_n == "unknown":
        return False
    return gold_n in said_n or (len(said_n) >= 4 and said_n in gold_n)


def _top_item(scores: dict[str, float], history: list[Observed]) -> str | None:
    if not scores:
        return None
    last = {e: o.turn.t for o in history for e in o.mentions}
    return max(scores, key=lambda c: (scores[c], last.get(c, -1.0)))


def _ranked_context(history: list[Observed], item: str | None, budget: int,
                    match: list[float] | None = None) -> tuple[Turn, ...]:
    """The last 2 turns, then turns that mention `item`: the most recent first, or,
    with `match` (a BM25 score per turn), the best matching first."""
    recent = history[-RECENT:]
    picked = {o.turn.idx: o.turn for o in recent}
    older = [(i, o) for i, o in enumerate(history[:-RECENT]) if item in o.mentions]
    if match is None:
        order = sorted(older, key=lambda p: -p[0])
    else:
        order = sorted(older, key=lambda p: (-match[p[0]], -p[0]))
    for _, o in order:
        if len(picked) >= budget:
            break
        picked[o.turn.idx] = o.turn
    return tuple(picked[i] for i in sorted(picked))


def contexts(session: Session, client: Caudal | None, run_id: str, decay: float,
             budget: int, strategies=STRATEGIES) -> list[Job]:
    """Replay the session and, at each probe, pick each strategy's context turns."""
    rankers: dict[str, Method] = {"decayed+cue+drop": DecayedCueDrop(decay)}
    if client is not None and any(s.startswith("caudal-user") for s in strategies):
        rankers["caudal-user"] = CaudalUser(client, run_id, decay)
    end = datetime.now(timezone.utc) - timedelta(minutes=1)
    anchor = end - timedelta(seconds=max([t.t for t in session.turns] + [p.t for p in session.probes]))
    for m in rankers.values():
        m.start(session.id, anchor)

    jobs: list[Job] = []
    history: list[Observed] = []
    try:
        for turn in session.turns:
            obs = Observed(turn, turn.mentions, turn.drops)
            history.append(obs)
            for m in rankers.values():
                m.observe(obs)
            for probe in (p for p in session.probes if p.after_turn == turn.idx):
                candidates = session.items_seen(turn.idx)
                for strategy in strategies:
                    if strategy == "full":
                        chosen = tuple(o.turn for o in history)
                    elif strategy == "last":
                        chosen = tuple(o.turn for o in history[-budget:])
                    elif strategy == "bm25":
                        scores = _Bm25Index(history).score(probe.text)
                        best = sorted(range(len(history)), key=lambda i: (scores[i], i))[-budget:]
                        chosen = tuple(history[i].turn for i in sorted(best))
                    elif strategy.removesuffix("+bm25") in rankers:
                        ranker = rankers[strategy.removesuffix("+bm25")]
                        ranked = ranker.rank(probe, probe.cue, candidates) if candidates else {}
                        match = _Bm25Index(history).score(probe.text) if strategy.endswith("+bm25") else None
                        chosen = _ranked_context(history, _top_item(ranked, history), budget, match)
                    else:
                        continue
                    stated = any(probe.answer in t.text for t in session.turns[: turn.idx + 1])
                    jobs.append(Job(session.id, session.family, probe, strategy, chosen,
                                    session.entities[probe.gold].name, stated))
    finally:
        for m in rankers.values():
            m.finish()
    return jobs


def run_jobs(claude: Claude, jobs: list[Job], workers: int = 8) -> list[dict]:
    def one(job: Job) -> dict:
        out = claude.answer(SYSTEM, render(job.turns, job.probe), SCHEMA)
        reply = out["json"]
        return {
            "session": job.session, "family": job.family, "probe": job.probe.id,
            "strategy": job.strategy, "turns": len(job.turns), "refused": out["refused"],
            "item_correct": (not out["refused"]) and same_item(reply["item"], job.gold_name),
            "value_stated": job.value_stated,
            "value_correct": (not out["refused"]) and correct(reply["answer"], job.probe.answer),
            "gold_item": job.gold_name, "gold_value": job.probe.answer,
            "item": reply["item"], "answer": reply["answer"],
        }

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, jobs))


def estimate(jobs: list[Job]) -> list[tuple[str, int, int]]:
    """Rough token counts per call: 4 characters per token, about 300 output tokens."""
    return [(ANSWER_MODEL, (len(SYSTEM) + len(render(j.turns, j.probe))) // 4 + 50, 300) for j in jobs]

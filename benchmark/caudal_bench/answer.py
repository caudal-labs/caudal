"""The answering layer: each strategy picks a few turns as context, Claude Sonnet 5.5
answers the probe from them, and the answer is right when it contains the gold value.

Strategies, all with the same budget of turns except `full`:
  full              every turn so far (the reference)
  last              the most recent turns
  bm25              the turns that best match the probe's words
  decayed+cue+drop  turns about the item this heuristic ranks first, plus the last 2
  caudal-user       turns about the item Caudal ranks first, plus the last 2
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
missing. Answer the new message in one short sentence with the specific value asked
for. If the turns you see do not settle it, give your best guess."""

STRATEGIES = ("full", "last", "bm25", "decayed+cue+drop", "caudal-user")
RECENT = 2  # ranked strategies always keep the last 2 turns


@dataclass(frozen=True)
class Job:
    session: str
    family: str
    probe: Probe
    strategy: str
    turns: tuple[Turn, ...]


def render(turns: tuple[Turn, ...], probe: Probe) -> str:
    lines = [f"[{t.speaker}] {t.text}" for t in turns]
    return "Conversation turns:\n" + "\n".join(lines) + f"\n\nNew message from the user: {probe.text}"


def normalize(text: str) -> str:
    return re.sub(r"[\s,]", "", text.lower())


def correct(answer: str, gold_value: str) -> bool:
    return normalize(gold_value) in normalize(answer)


def _top_item(scores: dict[str, float], history: list[Observed]) -> str | None:
    if not scores:
        return None
    last = {e: o.turn.t for o in history for e in o.mentions}
    return max(scores, key=lambda c: (scores[c], last.get(c, -1.0)))


def _ranked_context(history: list[Observed], item: str | None, budget: int) -> tuple[Turn, ...]:
    recent = history[-RECENT:]
    picked = {o.turn.idx: o.turn for o in recent}
    for o in reversed(history[:-RECENT]):
        if len(picked) >= budget:
            break
        if item in o.mentions:
            picked[o.turn.idx] = o.turn
    return tuple(picked[i] for i in sorted(picked))


def contexts(session: Session, client: Caudal | None, run_id: str, decay: float,
             budget: int, strategies=STRATEGIES) -> list[Job]:
    """Replay the session and, at each probe, pick each strategy's context turns."""
    rankers: dict[str, Method] = {"decayed+cue+drop": DecayedCueDrop(decay)}
    if client is not None and "caudal-user" in strategies:
        rankers["caudal-user"] = CaudalUser(client, run_id)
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
                    elif strategy in rankers:
                        ranked = rankers[strategy].rank(probe, probe.cue, candidates) if candidates else {}
                        chosen = _ranked_context(history, _top_item(ranked, history), budget)
                    else:
                        continue
                    jobs.append(Job(session.id, session.family, probe, strategy, chosen))
    finally:
        for m in rankers.values():
            m.finish()
    return jobs


def run_jobs(claude: Claude, jobs: list[Job], workers: int = 8) -> list[dict]:
    def one(job: Job) -> dict:
        out = claude.answer(SYSTEM, render(job.turns, job.probe))
        return {
            "session": job.session, "family": job.family, "probe": job.probe.id,
            "strategy": job.strategy, "turns": len(job.turns),
            "correct": (not out["refused"]) and correct(out["text"], job.probe.answer),
            "refused": out["refused"], "gold": job.probe.answer, "answer": out["text"],
        }

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, jobs))


def estimate(jobs: list[Job]) -> list[tuple[str, int, int]]:
    """Rough token counts per call: 4 characters per token, about 300 output tokens."""
    return [(ANSWER_MODEL, (len(SYSTEM) + len(render(j.turns, j.probe))) // 4 + 50, 300) for j in jobs]

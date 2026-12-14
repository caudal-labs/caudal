"""The ranking layer: replay each session through every method and score the probes.

No LLM is involved. A method is right when it puts the probe's gold item first
among the items mentioned so far.
"""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from statistics import mean

from .methods import Method, Observed
from .model import Session


@dataclass(frozen=True)
class Outcome:
    session: str
    family: str
    probe: str
    method: str
    acc1: float  # 1/ties when the gold item shares the top score, else 0
    rr: float  # expected reciprocal rank, averaged over every order of the ties
    rank: float  # expected rank of the gold item, 1 is best
    candidates: int
    top: str  # the item the method put first (one of them, when tied)
    gold: str


def score_ranking(scores: dict[str, float], gold: str) -> tuple[float, float, float]:
    g = scores[gold]
    above = sum(1 for s in scores.values() if s > g)
    ties = sum(1 for s in scores.values() if s == g)  # includes the gold item
    acc1 = 1.0 / ties if above == 0 else 0.0
    rr = mean(1.0 / (above + j) for j in range(1, ties + 1))
    return acc1, rr, above + (ties + 1) / 2


def run_session(session: Session, methods: list[Method], end: datetime) -> list[Outcome]:
    last_t = max([t.t for t in session.turns] + [p.t for p in session.probes])
    anchor = end - timedelta(seconds=last_t)
    probes_after: dict[int, list] = defaultdict(list)
    for p in session.probes:
        probes_after[p.after_turn].append(p)

    outcomes: list[Outcome] = []
    for method in methods:
        method.start(session.id, anchor)
        try:
            for turn in session.turns:
                method.observe(Observed(turn, turn.mentions, turn.drops))
                for probe in probes_after.get(turn.idx, []):
                    candidates = session.items_seen(turn.idx)
                    if probe.gold not in candidates:
                        # With extracted labels the gold item may never be labelled:
                        # no method can rank it, so every method misses.
                        outcomes.append(Outcome(
                            session=session.id, family=session.family, probe=probe.id,
                            method=method.name, acc1=0.0, rr=0.0, rank=float("inf"),
                            candidates=len(candidates), top="", gold=probe.gold,
                        ))
                        continue
                    scores = method.rank(probe, probe.cue, candidates)
                    acc1, rr, rank = score_ranking(scores, probe.gold)
                    top = max(candidates, key=lambda c: scores[c])
                    outcomes.append(Outcome(
                        session=session.id, family=session.family, probe=probe.id,
                        method=method.name, acc1=acc1, rr=rr, rank=rank,
                        candidates=len(candidates), top=top, gold=probe.gold,
                    ))
        finally:
            method.finish()
    return outcomes


def run(sessions: list[Session], methods: list[Method], progress=None) -> list[Outcome]:
    # Every session ends a minute before now. With the event clock, Caudal decays
    # from these timestamps; ranks do not depend on how long ago the session ended.
    end = datetime.now(timezone.utc) - timedelta(minutes=1)
    outcomes: list[Outcome] = []
    for i, s in enumerate(sessions):
        outcomes += run_session(s, methods, end)
        if progress:
            progress(i + 1, len(sessions))
    return outcomes


def bootstrap_ci(values: list[float], n: int = 2000, seed: int = 0) -> tuple[float, float]:
    if not values:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def summarize(outcomes: list[Outcome]) -> dict:
    by = defaultdict(list)
    for o in outcomes:
        by[(o.method, o.family)].append(o)
        by[(o.method, "all")].append(o)
    summary = {}
    for (method, family), group in by.items():
        acc = [o.acc1 for o in group]
        summary.setdefault(method, {})[family] = {
            "n": len(group),
            "acc1": mean(acc),
            "acc1_ci": bootstrap_ci(acc),
            "mrr": mean(o.rr for o in group),
        }
    return summary


def to_rows(outcomes: list[Outcome]) -> list[dict]:
    return [asdict(o) for o in outcomes]

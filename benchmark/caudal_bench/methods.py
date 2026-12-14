"""Ways to rank the candidate items for a probe.

Every method sees the same turns, with the same entity mentions, in order. When a
probe comes, the method returns a score for each candidate item: the item the
probe refers to should get the highest score.

The Python baselines use the same intensities as the Caudal events (see events.py)
and the same decay rate as the server, so `decayed` differs from `caudal-focus` only
by the graph: Caudal also counts the co-mention edges. `decayed+cue+drop` is the
heuristic a developer would write with the same entity labels Caudal gets.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from .client import Caudal
from .events import DROP_ATTENTION, USER_NODE, intensity, turn_events, turn_modulations
from .model import Probe, Turn

DEFAULT_DECAY_PER_BUCKET = 0.0253  # the server default (caudal.decay-per-bucket)
BUCKET_SECONDS = 30.0  # the server default (caudal.bucket-size-seconds)

_STOPWORDS = frozenset(
    "a an and are as at be but by can do does for from has have how i i'd i'm in is it its "
    "it's me my of on one or so that the their them then there this to us was we what what's "
    "which with you your ok and again back going".split()
)


def decay_weight(age_seconds: float, decay_per_bucket: float) -> float:
    return (1.0 - decay_per_bucket) ** (max(age_seconds, 0.0) / BUCKET_SECONDS)


def half_life_minutes(decay_per_bucket: float) -> float:
    return BUCKET_SECONDS * math.log(0.5) / math.log(1.0 - decay_per_bucket) / 60.0


def tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOPWORDS]


@dataclass
class Observed:
    """A turn as a method sees it: the text, the time and the mentioned entities."""

    turn: Turn
    mentions: tuple[str, ...]
    drops: tuple[str, ...]


class Method:
    name: str = ""
    uses_caudal = False

    def start(self, session_id: str, anchor: datetime) -> None:
        self.history: list[Observed] = []

    def observe(self, obs: Observed) -> None:
        self.history.append(obs)

    def rank(self, probe: Probe, cue: tuple[str, ...], candidates: list[str]) -> dict[str, float]:
        raise NotImplementedError

    def finish(self) -> None:
        pass


class Recency(Method):
    """Score = time of the item's last mention."""

    name = "recency"

    def rank(self, probe, cue, candidates):
        last: dict[str, float] = {}
        for obs in self.history:
            for e in obs.mentions:
                last[e] = obs.turn.t
        return {c: last.get(c, -1.0) for c in candidates}


class Frequency(Method):
    """Score = number of turns that mention the item."""

    name = "frequency"

    def rank(self, probe, cue, candidates):
        counts = Counter(e for obs in self.history for e in obs.mentions)
        return {c: float(counts[c]) for c in candidates}


class _DecayMethod(Method):
    def __init__(self, decay_per_bucket: float = DEFAULT_DECAY_PER_BUCKET):
        self.decay = decay_per_bucket


class Decayed(_DecayMethod):
    """Score = sum of mention intensities, each decayed by its age: recency and
    frequency in one number."""

    name = "decayed"

    def rank(self, probe, cue, candidates):
        return _decayed_scores(self.history, probe.t, candidates, self.decay)


class DecayedCueDrop(_DecayMethod):
    """The hand-written rival to Caudal, given the same entity labels. When the probe
    names an entity, count only the turns that mention it; otherwise count all turns.
    Entities the user dropped keep 5% of their score, like Caudal's modulation."""

    name = "decayed+cue+drop"

    def rank(self, probe, cue, candidates):
        turns = self.history
        if cue:
            turns = [o for o in self.history if set(o.mentions) & set(cue)] or self.history
        scores = _decayed_scores(turns, probe.t, candidates, self.decay)
        dropped = {e for o in self.history for e in o.drops}
        return {c: s * (DROP_ATTENTION if c in dropped else 1.0) for c, s in scores.items()}


def _decayed_scores(history: list[Observed], now: float, candidates: list[str], decay: float) -> dict[str, float]:
    scores: dict[str, float] = defaultdict(float)
    for obs in history:
        w = intensity(obs.turn) * decay_weight(now - obs.turn.t, decay)
        for e in obs.mentions:
            scores[e] += w
    return {c: scores.get(c, 0.0) for c in candidates}


class _Bm25Index:
    def __init__(self, history: list[Observed], k1: float = 1.5, b: float = 0.75):
        self.docs = [Counter(tokens(o.turn.text)) for o in history]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = (sum(self.lengths) / len(self.docs)) if self.docs else 0.0
        df = Counter(w for d in self.docs for w in d)
        n = len(self.docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.k1, self.b = k1, b

    def score(self, query: str) -> list[float]:
        q = tokens(query)
        out = []
        for doc, length in zip(self.docs, self.lengths):
            s = 0.0
            for w in q:
                f = doc.get(w, 0)
                if f:
                    norm = f + self.k1 * (1 - self.b + self.b * length / (self.avg or 1))
                    s += self.idf[w] * f * (self.k1 + 1) / norm
            out.append(s)
        return out


class Bm25(Method):
    """Keyword retrieval: score = best BM25 match of the probe text among the turns
    that mention the item. A probe that shares no words with any turn ties everything."""

    name = "bm25"

    def rank(self, probe, cue, candidates):
        scores = _Bm25Index(self.history).score(probe.text)
        best: dict[str, float] = defaultdict(float)
        for obs, s in zip(self.history, scores):
            for e in obs.mentions:
                best[e] = max(best[e], s)
        return {c: best.get(c, 0.0) for c in candidates}


class Bm25Decayed(_DecayMethod):
    """Retrieve, then weigh by recency: take the 8 turns that best match the probe
    text, and score items by their decayed mentions in those turns only. With no
    match, fall back to `decayed` over all turns. The strongest non-Caudal baseline."""

    name = "bm25+decayed"
    top_k = 8

    def rank(self, probe, cue, candidates):
        scores = _Bm25Index(self.history).score(probe.text)
        ranked = sorted((s, i) for i, s in enumerate(scores) if s > 0)[-self.top_k:]
        if not ranked:
            return _decayed_scores(self.history, probe.t, candidates, self.decay)
        picked = [self.history[i] for _, i in ranked]
        return _decayed_scores(picked, probe.t, candidates, self.decay)


@dataclass
class _CaudalSession:
    client: Caudal
    space: str
    anchor: datetime
    queried: dict[str, float] = field(default_factory=dict)


class CaudalFocus(Method):
    """Score = the item's /focus score. Ignores what the probe says."""

    name = "caudal-focus"
    uses_caudal = True

    def __init__(self, client: Caudal, run_id: str, decay_per_bucket: float = DEFAULT_DECAY_PER_BUCKET):
        self.client, self.run_id = client, run_id
        self.half_life_seconds = half_life_minutes(decay_per_bucket) * 60.0

    def start(self, session_id, anchor):
        super().start(session_id, anchor)
        self.space = f"bench:{self.run_id}:{self.name}:{session_id}"
        self.anchor = anchor
        self.client.delete_space(self.space)
        # The space's own half-life, so the server's default decay does not matter.
        self.client.set_half_life(self.space, self.half_life_seconds)

    def observe(self, obs):
        super().observe(obs)
        self.client.ingest(
            self.space,
            turn_events(obs.turn, obs.mentions, self.anchor),
            turn_modulations(obs.drops),
        )

    def rank(self, probe, cue, candidates):
        focus = self.client.focus(self.space)
        return {c: focus.get(c, 0.0) for c in candidates}

    def finish(self):
        self.client.delete_space(self.space)


class CaudalCue(CaudalFocus):
    """When the probe names an entity (such as a topic), score = /next from that
    entity, with /focus to break ties. Without a cue, the same as caudal-focus."""

    name = "caudal"

    def rank(self, probe, cue, candidates):
        focus = self.client.focus(self.space)
        if not cue:
            return {c: focus.get(c, 0.0) for c in candidates}
        nxt: dict[str, float] = defaultdict(float)
        for src in cue:
            for e, s in self.client.next(self.space, src).items():
                nxt[e] += s
        # /next decides; /focus only orders the items /next scores the same.
        top = max(focus.values(), default=0.0) or 1.0
        return {c: nxt.get(c, 0.0) + 1e-6 * focus.get(c, 0.0) / top for c in candidates}


class CaudalUser(CaudalCue):
    """Like `caudal`, but without a cue it asks /next from the user's node: the
    user's own decayed edges, with modulation. /focus instead adds up every edge that
    touches an item, so items listed or compared together get extra weight."""

    name = "caudal-user"

    def rank(self, probe, cue, candidates):
        if cue:
            return super().rank(probe, cue, candidates)
        mine = self.client.next(self.space, USER_NODE)
        return {c: mine.get(c, 0.0) for c in candidates}


def all_methods(client: Caudal | None, run_id: str, decay_per_bucket: float) -> list[Method]:
    d = decay_per_bucket
    methods: list[Method] = [
        Recency(), Frequency(), Decayed(d), Bm25(), Bm25Decayed(d), DecayedCueDrop(d),
    ]
    if client is not None:
        methods += [CaudalFocus(client, run_id, d), CaudalCue(client, run_id, d), CaudalUser(client, run_id, d)]
    return methods

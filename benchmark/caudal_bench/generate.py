"""Seeded generator of multi-topic chat sessions with probes.

Each family is a short script of segments. A segment is a run of user/assistant
exchanges about one domain that ends on one item (the user "settles" on it). The
probe's gold item is always the last item mentioned in the thread the probe points
to, so the right answer follows from the story, not from any method under test.

Families:
  single       one topic; the probe refers to the last item. Control: recency wins.
  aside        long topic A, a one- or two-exchange aside about B, then a probe
               with no cue that refers back to A.
  stale        long topic A, then a switch to a short topic B; the probe has no cue
               and refers to B. Mention counts favour A.
  return       topic A, then a longer topic B, then a probe that names A's topic.
  interleaved  A, B, A, B; the probe names A's topic.
  drop         topic A, then B, then the user drops B; the probe has no cue and
               refers to A.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .domains import DOMAINS, Domain, item_id, topic_id
from .model import Entity, Probe, Session, Turn, validate

FAMILIES = ("single", "aside", "stale", "return", "interleaved", "drop")


@dataclass
class _Builder:
    rng: random.Random
    t: float = 0.0
    turns: list[Turn] = field(default_factory=list)
    entities: dict[str, Entity] = field(default_factory=dict)

    def _add(self, speaker, text, mentions, drops, gap, emphasis=1.0):
        if self.turns:
            self.t += self.rng.uniform(*gap)
        self.turns.append(
            Turn(idx=len(self.turns), speaker=speaker, text=text, t=round(self.t, 1),
                 mentions=tuple(dict.fromkeys(mentions)), drops=tuple(drops), emphasis=emphasis)
        )

    def user(self, text, mentions=(), drops=(), emphasis=1.0):
        self._add("user", text, mentions, drops, (15, 60), emphasis)

    def assistant(self, text, mentions=()):
        self._add("assistant", text, mentions, (), (4, 12))

    def register(self, d: Domain):
        tid = topic_id(d)
        self.entities[tid] = Entity(id=tid, name=d.plural, kind="topic", domain=d.key)
        for name, attrs in d.items.items():
            iid = item_id(d, name)
            self.entities[iid] = Entity(id=iid, name=name, kind="item", domain=d.key, attrs=dict(attrs))


@dataclass
class _Thread:
    """What one domain's conversation has covered so far."""

    domain: Domain
    pool: list[str]  # the item names this thread talks about
    last: str | None = None  # the last item mentioned


def _ask(b: _Builder, th: _Thread, name: str):
    d = th.domain
    key = b.rng.choice(list(d.attrs))
    label, value, iid = d.attrs[key], d.items[name][key], item_id(d, name)
    if b.rng.random() < 0.3:
        b.user(f"For the {d.singular}, what's the {label} of the {name}?", [topic_id(d), iid])
    else:
        b.user(b.rng.choice([
            f"What's the {label} of the {name}?",
            f"How about the {name}, what's its {label}?",
            f"Can you check the {label} on the {name}?",
        ]), [iid])
    b.assistant(f"The {label} of the {name} is {value}.", [iid])
    th.last = name


def _compare(b: _Builder, th: _Thread, first: str, second: str):
    d = th.domain
    key = b.rng.choice(list(d.attrs))
    label = d.attrs[key]
    a_id, b_id = item_id(d, first), item_id(d, second)
    b.user(f"How does the {first} compare to the {second} on {label}?", [a_id, b_id])
    b.assistant(
        f"On {label}, the {first} has {d.items[first][key]} and the {second} has {d.items[second][key]}.",
        [a_id, b_id],
    )
    th.last = second


def _settle(b: _Builder, th: _Thread, name: str):
    d, iid = th.domain, item_id(th.domain, name)
    b.user(b.rng.choice([
        f"I think I like the {name} best.",
        f"The {name} looks like the one for me.",
        f"Let's go with the {name} for now.",
    ]), [iid], emphasis=2.0)
    b.assistant(f"The {name} is a solid {d.singular} choice.", [topic_id(d), iid])
    th.last = name


def _segment(b: _Builder, th: _Thread, exchanges: int, opener: str | None):
    """Talk about one thread for `exchanges` exchanges and settle on one item."""
    d = th.domain
    if opener is not None:
        names = th.pool[:3]
        b.user(opener, [topic_id(d)])
        listed = ", the ".join(names[:-1]) + f" and the {names[-1]}"
        b.assistant(
            f"For {d.plural}, I'd look at the {listed}.",
            [topic_id(d), *(item_id(d, n) for n in names)],
        )
        exchanges -= 1
    final = b.rng.choice(th.pool)
    for _ in range(max(exchanges - 1, 0)):
        if b.rng.random() < 0.3:
            first, second = b.rng.sample(th.pool, 2)
            _compare(b, th, first, second)
        else:
            _ask(b, th, b.rng.choice(th.pool))
    _settle(b, th, final)


def _aside(b: _Builder, th: _Thread):
    d = th.domain
    name = b.rng.choice(th.pool)
    iid = item_id(d, name)
    keys = b.rng.sample(list(d.attrs), 2)
    b.user(
        f"Quick unrelated question: what's the {d.attrs[keys[0]]} of the {name} {d.singular}?",
        [topic_id(d), iid],
    )
    b.assistant(f"The {d.attrs[keys[0]]} of the {name} is {d.items[name][keys[0]]}.", [iid])
    if b.rng.random() < 0.5:
        b.user(f"And its {d.attrs[keys[1]]}?", [iid])
        b.assistant(f"The {d.attrs[keys[1]]} of the {name} is {d.items[name][keys[1]]}.", [iid])
    th.last = name


def _probe(b: _Builder, th: _Thread, pid: str, style: str) -> Probe:
    """style: "cue" names the thread's topic; "pronoun" says "it"; "liked" says "the one I liked"."""
    d = th.domain
    assert th.last is not None
    key = b.rng.choice(list(d.attrs))
    label = d.attrs[key]
    cue: tuple[str, ...] = ()
    if style == "cue":
        text = f"Going back to the {d.plural}, what was the {label} of the one I liked?"
        cue = (topic_id(d),)
    elif style == "liked":
        text = f"Ok. So what was the {label} of the one I liked?"
    else:
        text = b.rng.choice([f"What's its {label}?", f"And what's the {label} on it?"])
    return Probe(
        id=pid,
        after_turn=len(b.turns) - 1,
        t=round(b.t + b.rng.uniform(15, 40), 1),
        text=text,
        cue=cue,
        gold=item_id(d, th.last),
        attribute=key,
        answer=d.items[th.last][key],
    )


def _open(d: Domain, rng: random.Random, first: bool) -> str:
    if first:
        return rng.choice([f"I'm shopping for {d.plural}.", f"Can you help me pick between some {d.plural}?"])
    return rng.choice([f"Let's switch to {d.plural} for a bit.", f"Different subject: I need to look at {d.plural}."])


def generate_session(family: str, index: int, seed: int) -> Session:
    rng = random.Random(f"{seed}:{family}:{index}")
    b = _Builder(rng)
    da, db = rng.sample(DOMAINS, 2)
    b.register(da)
    b.register(db)
    a = _Thread(da, rng.sample(list(da.items), 3))
    c = _Thread(db, rng.sample(list(db.items), 3))
    pid = f"{family}-{index:03d}-p1"

    if family == "single":
        _segment(b, a, rng.randint(5, 8), _open(da, rng, True))
        probe = _probe(b, a, pid, "pronoun")
    elif family == "aside":
        _segment(b, a, rng.randint(6, 9), _open(da, rng, True))
        _aside(b, c)
        probe = _probe(b, a, pid, "pronoun")
        probe = Probe(**{**probe.__dict__, "text": "Ok, back to what we were doing. " + probe.text})
    elif family == "stale":
        _segment(b, a, rng.randint(10, 15), _open(da, rng, True))
        _segment(b, c, rng.randint(3, 5), _open(db, rng, False))
        probe = _probe(b, c, pid, "pronoun")
    elif family == "return":
        _segment(b, a, rng.randint(5, 8), _open(da, rng, True))
        _segment(b, c, rng.randint(6, 10), _open(db, rng, False))
        probe = _probe(b, a, pid, "cue")
    elif family == "interleaved":
        _segment(b, a, rng.randint(3, 4), _open(da, rng, True))
        _segment(b, c, rng.randint(3, 4), _open(db, rng, False))
        _segment(b, a, rng.randint(3, 4), f"Back to the {da.plural}.")
        _segment(b, c, rng.randint(3, 4), f"Ok, and the {db.plural} again.")
        probe = _probe(b, a, pid, "cue")
    elif family == "drop":
        _segment(b, a, rng.randint(5, 8), _open(da, rng, True))
        _segment(b, c, rng.randint(4, 6), _open(db, rng, False))
        dropped = [topic_id(db), *(item_id(db, n) for n in c.pool)]
        b.user(f"Forget the {db.plural}, I'm not getting one after all.", [topic_id(db)], drops=dropped)
        b.assistant(f"Understood, I'll set the {db.plural} aside.", [topic_id(db)])
        probe = _probe(b, a, pid, "liked")
    else:
        raise ValueError(f"unknown family {family}")

    session = Session(
        id=f"{family}-{index:03d}",
        family=family,
        entities=dict(b.entities),
        turns=tuple(b.turns),
        probes=(probe,),
    )
    validate(session)
    return session


def generate(per_family: int, seed: int, families: tuple[str, ...] = FAMILIES) -> list[Session]:
    return [generate_session(f, i, seed) for f in families for i in range(per_family)]

from datetime import datetime, timezone

import pytest

from caudal_bench.events import turn_events, turn_modulations
from caudal_bench.generate import FAMILIES, generate, generate_session
from caudal_bench.methods import (
    Decayed,
    DecayedCueDrop,
    Frequency,
    Observed,
    Recency,
    decay_weight,
    half_life_minutes,
)
from caudal_bench.model import Entity, Probe, Session, Turn, load_sessions, save_sessions, validate
from caudal_bench.rank import run_session, score_ranking

ANCHOR = datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_generator_is_deterministic():
    assert generate(3, seed=1) == generate(3, seed=1)
    assert generate(3, seed=1) != generate(3, seed=2)


@pytest.mark.parametrize("family", FAMILIES)
def test_gold_is_last_item_of_its_thread(family):
    for i in range(20):
        s = generate_session(family, i, seed=7)
        validate(s)
        (p,) = s.probes
        gold_domain = s.entities[p.gold].domain
        last = [e for t in s.turns[: p.after_turn + 1] for e in t.mentions
                if s.entities[e].kind == "item" and s.entities[e].domain == gold_domain][-1]
        assert last == p.gold


def test_families_test_what_they_claim():
    for i in range(20):
        aside = generate_session("aside", i, seed=7)
        p = aside.probes[0]
        last_item = [e for t in aside.turns for e in t.mentions if aside.entities[e].kind == "item"][-1]
        assert last_item != p.gold  # the aside's item is the most recent one
        assert not p.cue
        ret = generate_session("return", i, seed=7)
        assert ret.probes[0].cue == (f"topic:{ret.entities[ret.probes[0].gold].domain}",)
        drop = generate_session("drop", i, seed=7)
        assert any(t.drops for t in drop.turns)


def test_sessions_round_trip(tmp_path):
    sessions = generate(2, seed=3)
    save_sessions(sessions, tmp_path / "s.jsonl")
    assert load_sessions(tmp_path / "s.jsonl") == sessions


@pytest.mark.parametrize(
    "scores, acc1, rr, rank",
    [
        ({"g": 3, "a": 2, "b": 1}, 1.0, 1.0, 1.0),
        ({"g": 2, "a": 3, "b": 1}, 0.0, 0.5, 2.0),
        ({"g": 1, "a": 1, "b": 0}, 0.5, 0.75, 1.5),  # a tie at the top counts as 1/2
        ({"g": 0, "a": 0, "b": 0}, 1 / 3, (1 + 1 / 2 + 1 / 3) / 3, 2.0),
    ],
)
def test_ties_are_scored_as_the_average_over_orders(scores, acc1, rr, rank):
    assert score_ranking(scores, "g") == pytest.approx((acc1, rr, rank))


def test_decay_matches_half_life():
    assert half_life_minutes(0.0253) == pytest.approx(13.5, abs=0.1)
    assert decay_weight(13.5 * 60, 0.0253) == pytest.approx(0.5, abs=0.01)


def _toy() -> Session:
    ent = {
        "topic:car": Entity("topic:car", "cars", "topic", "car"),
        "car:a": Entity("car:a", "A", "item", "car", {"price": "$1"}),
        "car:b": Entity("car:b", "B", "item", "car", {"price": "$2"}),
        "bike:c": Entity("bike:c", "C", "item", "bike", {"price": "$3"}),
    }
    turns = (
        Turn(0, "user", "cars: a and b", 0, ("topic:car", "car:a", "car:b")),
        Turn(1, "user", "b", 30, ("car:b",)),
        Turn(2, "user", "b", 60, ("car:b",)),
        Turn(3, "user", "a for the car", 300, ("topic:car", "car:a")),
        Turn(4, "user", "c", 330, ("bike:c",)),
        Turn(5, "user", "forget bikes", 340, (), ("bike:c",)),
    )
    probe = Probe("p", 5, 350, "the car one?", ("topic:car",), "car:a", "price", "$1")
    return Session("toy", "toy", ent, turns, (probe,))


def test_baselines_on_a_toy_session():
    s = _toy()
    validate(s)
    by = {o.method: o for o in run_session(s, [Recency(), Frequency(), Decayed(0.0253), DecayedCueDrop(0.0253)],
                                            ANCHOR)}
    assert by["recency"].top == "bike:c"
    assert by["frequency"].top == "car:b"
    assert by["decayed+cue+drop"].top == "car:a"  # cue keeps car turns, drop removes the bike


def test_turn_events_link_user_and_co_mentions():
    t = Turn(0, "assistant", "x", 10, ("topic:car", "car:a"), emphasis=2.0)
    events = turn_events(t, t.mentions, ANCHOR)
    pairs = {(e["src"], e["dst"]) for e in events}
    assert pairs == {("user:me", "topic:car"), ("user:me", "car:a"), ("topic:car", "car:a"), ("car:a", "topic:car")}
    assert {e["intensity"] for e in events} == {1.0}  # assistant 0.5 x emphasis 2
    assert events[0]["timestamp"] == "2026-01-01T00:00:10Z"
    assert turn_modulations(("bike:c",)) == [{"entity": "bike:c", "attention": 0.05}]


def test_observed_is_what_methods_see():
    s = _toy()
    m = Recency()
    m.start("toy", ANCHOR)
    for t in s.turns:
        m.observe(Observed(t, t.mentions, t.drops))
    assert len(m.history) == len(s.turns)

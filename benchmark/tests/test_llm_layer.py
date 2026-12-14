import json
from types import SimpleNamespace

from caudal_bench.answer import _ranked_context, contexts, correct, same_item
from caudal_bench.extract import extract_session, quality
from caudal_bench.generate import generate_session
from caudal_bench.llm import Claude
from caudal_bench.methods import Observed
from caudal_bench.model import Turn


class FakeMessages:
    """Answers extraction calls with the oracle labels of the turn named in the prompt."""

    def __init__(self, session):
        self.session = session
        self.calls = 0

    def create(self, **req):
        self.calls += 1
        prompt = req["messages"][0]["content"]
        if prompt.startswith("Topics:"):
            probe = next(p for p in self.session.probes if p.text in prompt)
            body = {"topics": list(probe.cue)}
        else:
            current = prompt.rsplit("Current turn (", 1)[1].split("): ", 1)[1]
            turn = next(t for t in self.session.turns if t.text == current)
            body = {"entities": list(turn.mentions), "drops": list(turn.drops), "decision": turn.emphasis > 1}
        return SimpleNamespace(
            stop_reason="end_turn",
            content=[SimpleNamespace(type="text", text=json.dumps(body))],
            usage=SimpleNamespace(input_tokens=100, output_tokens=10),
        )


def test_extraction_round_trip_with_perfect_labels(tmp_path):
    s = generate_session("drop", 0, seed=7)
    fake = FakeMessages(s)
    claude = Claude(tmp_path, client=SimpleNamespace(messages=fake))
    x = extract_session(claude, s, workers=1)
    q = quality([s], [x])
    assert all(v["precision"] == 1.0 and v["recall"] == 1.0 for v in q.values())
    assert claude.usage.calls == fake.calls > 0

    again = Claude(tmp_path, client=SimpleNamespace(messages=fake))
    extract_session(again, s, workers=1)
    assert again.usage.calls == 0 and again.usage.cached == fake.calls  # served from the disk cache


def test_answers_are_graded_by_the_gold_value():
    assert correct("The Velora X3 costs $31,400.", "$31,400")
    assert correct("It weighs 7.3kg", "7.3 kg")
    assert not correct("It weighs 6.1 kg", "7.3 kg")


def test_ranked_context_keeps_the_last_turns_and_the_top_item():
    turns = [Turn(i, "user", f"t{i}", i * 10.0, ("a",) if i in (1, 3) else ("b",)) for i in range(8)]
    history = [Observed(t, t.mentions, ()) for t in turns]
    picked = _ranked_context(history, "a", budget=4)
    assert [t.idx for t in picked] == [1, 3, 6, 7]


def test_every_strategy_gets_a_context_without_caudal():
    s = generate_session("return", 1, seed=7)
    jobs = contexts(s, None, "test", 0.1591, 6, ("full", "last", "bm25", "decayed+cue+drop"))
    by = {j.strategy: j for j in jobs}
    assert len(by["full"].turns) == len(s.turns)
    assert len(by["last"].turns) == 6
    ranked = by["decayed+cue+drop"].turns
    assert len(ranked) <= 6
    assert [t.idx for t in ranked[-2:]] == [len(s.turns) - 2, len(s.turns) - 1]


def test_item_names_do_not_double_the_article():
    from caudal_bench.generate import generate
    for s in generate(10, seed=7):
        for t in s.turns:
            assert "the The" not in t.text and "The The" not in t.text


def test_item_names_match_loosely_but_not_wrongly():
    assert same_item("Lumen", "the Lumen offer")
    assert same_item("the Velora X3", "Velora X3")
    assert same_item("retry_policy.py", "retry_policy.py")
    assert not same_item("Northwind", "the Lumen offer")
    assert not same_item("unknown", "Velora X3")
    assert not same_item("X3", "Velora X3")  # too short to count

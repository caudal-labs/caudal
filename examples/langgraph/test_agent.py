"""Runs the graph with fake models, so it needs no API key: checks that Caudal, not
recency, decides which turns go into the prompt.

    uv run --with pytest --with-editable ./python --with langgraph --with anthropic pytest examples/langgraph
"""

from __future__ import annotations

import caudal
import pytest

from agent import SCRIPT, USER, build, chat

LABELS = {  # what Claude Haiku would extract from each scripted message
    SCRIPT[0]: ["topic:strollers", "product:koala-trek"],
    SCRIPT[1]: ["topic:strollers", "product:brisa-duo"],
    SCRIPT[2]: ["product:koala-trek"],
    SCRIPT[3]: ["topic:cars", "product:velora-sport"],
    SCRIPT[4]: ["product:velora-sport", "product:norte-max"],
    SCRIPT[5]: ["product:norte-max"],
    SCRIPT[6]: ["topic:strollers"],
}


class FakeModels:
    def __init__(self):
        self.prompts: list[list[str]] = []

    def extract(self, text, previous, known):
        if text not in LABELS:  # an assistant reply: it names nothing
            return {"entities": [], "topics": [], "drops": [], "decision": False}
        return {"entities": LABELS[text], "decision": "I like" in text,
                "topics": ["topic:strollers"] if text.startswith("Ok. Back") else [],
                "drops": ["topic:cars", "product:velora-sport"] if "forget the cars" in text else []}

    def answer(self, context, message):
        self.prompts.append([t["text"] for t in context])
        return f"reply {len(self.prompts)}"


@pytest.fixture
def mem(tmp_path):
    return caudal.connect(db=tmp_path / "c.db")


def test_coming_back_to_a_topic_brings_back_its_turns(mem):
    models = FakeModels()
    app = build(mem, models)
    for message in SCRIPT:
        chat(app, "chat:test", message, show=False)
    last = models.prompts[-1]
    assert SCRIPT[0] in last and SCRIPT[2] in last  # the Koala Trek's weight, and the choice
    assert SCRIPT[4] not in last  # the car turns stay out, apart from the last 2 turns
    assert len(last) <= 6


def test_a_stated_choice_counts_double(mem):
    app = build(mem, FakeModels())
    for message in SCRIPT[:3]:
        chat(app, "chat:test", message, show=False)
    mine = {i["id"]: i["score"] for i in mem.next("chat:test", USER, k=10)}
    assert mine["product:koala-trek"] == pytest.approx(3.0, rel=0.05)  # named once, then chosen at 2
    assert mine["product:brisa-duo"] == pytest.approx(1.0, rel=0.05)


def test_forget_turns_a_topic_down(mem):
    app = build(mem, FakeModels())
    for message in SCRIPT[:4] + ["Please forget the cars, we'll take the bus."]:
        chat(app, "chat:test", message, show=False)
    ranked = [i["id"] for i in mem.next("chat:test", USER, k=10)]
    assert ranked.index("topic:strollers") < ranked.index("topic:cars")


def test_a_message_that_names_an_item_gets_that_items_turns(mem):
    models = FakeModels()
    app = build(mem, models)
    for message in SCRIPT[:6]:  # ends with "How big is the Norte Max's boot?"
        chat(app, "chat:test", message, show=False)
    assert SCRIPT[4] in models.prompts[-1]  # the turn that introduced the Norte Max
    assert SCRIPT[0] not in models.prompts[-1]


def test_two_named_items_keep_user_score_when_unlinked_to_current_topic(mem):
    compare = "Wait, for the cars, would the Koala Trek fit better than the Velora Sport?"

    class TopicCompareModels(FakeModels):
        def extract(self, text, previous, known):
            if text == compare:
                return {
                    "entities": ["product:koala-trek", "product:velora-sport"],
                    "topics": ["topic:cars"],
                    "drops": [],
                    "decision": False,
                }
            return super().extract(text, previous, known)

    models = TopicCompareModels()
    app = build(mem, models)
    for message in SCRIPT[:6]:
        chat(app, "chat:test", message, show=False)
    chat(app, "chat:test", compare, show=False)

    last = models.prompts[-1]
    assert SCRIPT[0] in last and SCRIPT[2] in last  # chosen earlier under user:me, not linked to topic:cars
    assert SCRIPT[3] not in last  # Velora Sport (linked to topic:cars) loses to the chosen Koala Trek

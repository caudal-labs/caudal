"""Run the SDK with a local model and inspect exactly what reached it."""

import asyncio

import caudal
import pytest

from stock_agent import Memory, NOTES, QUESTION, QuoteModel, answer


def remember(db):
    async def record():
        memory = Memory(caudal.Store(db), "shop")
        for i, note in enumerate(NOTES):
            await answer(memory, NOTES[:i], note, QuoteModel())

    asyncio.run(record())


def test_reopen_selects_the_choice_over_a_more_recent_alternative(tmp_path):
    db = tmp_path / "chat.db"
    remember(db)
    model = QuoteModel()
    memory = Memory(caudal.Store(db), "shop")
    links = memory.store.next("shop", "stock")
    assert [link["id"] for link in links] == ["300 units", "350 units"]
    assert links[0]["score"] == pytest.approx(3, rel=0.05)
    assert links[1]["score"] == pytest.approx(1, rel=0.05)
    reply = asyncio.run(answer(memory, NOTES, QUESTION, model))
    assert model.prompt == [NOTES[0], NOTES[1], QUESTION]
    assert reply == NOTES[1]


def test_explicit_item_and_unseen_space(tmp_path):
    db = tmp_path / "chat.db"
    remember(db)
    model = QuoteModel()
    store = caudal.Store(db)
    question = "For stock, what about 350 units?"
    asyncio.run(answer(Memory(store, "shop"), NOTES, question, model))
    assert model.prompt == [NOTES[2], question]
    asyncio.run(answer(Memory(store, "other"), [], QUESTION, model))
    assert model.prompt == [QUESTION]


def test_another_choice_changes_the_recalled_turns(tmp_path):
    memory = Memory(caudal.Store(tmp_path / "chat.db"), "shop")
    model = QuoteModel()
    notes = ["I choose 350 units for stock.", NOTES[0], NOTES[4]]
    for i, note in enumerate(notes):
        asyncio.run(answer(memory, notes[:i], note, model))
    reply = asyncio.run(answer(memory, notes, QUESTION, model))
    assert model.prompt == [notes[0], QUESTION]
    assert reply == notes[0]


def test_only_a_matching_completed_report_reaches_the_model(tmp_path):
    db = tmp_path / "chat.db"
    remember(db)
    report = {"state": "succeeded", "stock": 300, "result": {"stockouts": 2, "trials": 5}}
    memory = Memory(caudal.Store(db), "shop", report)
    model = QuoteModel()
    reply = asyncio.run(answer(memory, NOTES, QUESTION, model))
    assert reply == "I choose 300 units for stock. Stock ran out in 2 of 5 simulations."
    for change in [{"stock": 350}, {"state": "pending"}, {"result": {"stockouts": 6, "trials": 5}}]:
        fresh = QuoteModel()
        rejected = Memory(memory.store, "shop", report | change)
        with pytest.raises(ValueError, match="forecast"):
            asyncio.run(answer(rejected, NOTES, QUESTION, fresh))
        assert not hasattr(fresh, "prompt")

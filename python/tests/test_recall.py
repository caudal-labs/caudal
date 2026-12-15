"""Tests for recall() on Store and Server."""

from __future__ import annotations

import json

import pytest

import caudal
from caudal.engine import Store


class Clock:
    def __init__(self, t: float = 1_000_000_020.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


def test_recall_breaks_topic_tie_with_user_score(tmp_path):
    store = Store(tmp_path / "c.db", clock=Clock())
    store.events("chat", [
        {"src": "user:me", "dst": "topic:strollers"},
        {"src": "topic:strollers", "dst": "product:koala-trek"},
        {"src": "user:me", "dst": "product:koala-trek"},
        {"src": "user:me", "dst": "topic:strollers"},
        {"src": "topic:strollers", "dst": "product:brisa-duo"},
        {"src": "user:me", "dst": "product:brisa-duo"},
        {"src": "user:me", "dst": "product:koala-trek", "intensity": 2},
    ])

    # next() from the topic alone ties both products and puts brisa-duo first alphabetically.
    assert [i["id"] for i in store.next("chat", "topic:strollers")] == [
        "product:brisa-duo",
        "product:koala-trek",
    ]

    got = store.recall("chat", user="user:me", topics=["topic:strollers"], k=5)
    assert [i["id"] for i in got] == ["product:koala-trek", "product:brisa-duo"]
    assert got[0]["score"] == pytest.approx(4.0)
    assert got[1]["score"] == pytest.approx(2.0)


def test_recall_excludes_unrelated_items_and_topics(tmp_path):
    store = Store(tmp_path / "c.db", clock=Clock())
    store.events("chat", [
        {"src": "user:me", "dst": "topic:strollers"},
        {"src": "topic:strollers", "dst": "product:koala-trek"},
        {"src": "topic:strollers", "dst": "topic:cars"},
        {"src": "user:me", "dst": "product:norte-max", "intensity": 10},
    ])

    got = store.recall("chat", user="user:me", topics=["topic:strollers"], k=5)
    assert got == [{"id": "product:koala-trek", "score": pytest.approx(1.0)}]


def test_recall_without_topics_falls_back_to_user_items(tmp_path):
    store = Store(tmp_path / "c.db", clock=Clock())
    store.events("chat", [
        {"src": "user:me", "dst": "topic:cars", "intensity": 5},
        {"src": "user:me", "dst": "product:velora-sport", "intensity": 1},
        {"src": "user:me", "dst": "product:norte-max", "intensity": 3},
    ])

    assert store.recall("chat", user="user:me", k=5) == [
        {"id": "product:norte-max", "score": pytest.approx(3.0)},
        {"id": "product:velora-sport", "score": pytest.approx(1.0)},
    ]


def test_recall_accepts_string_deduplicates_topics_and_respects_k(tmp_path):
    store = Store(tmp_path / "c.db", clock=Clock())
    store.events("chat", [
        {"src": "topic:strollers", "dst": "product:alpha"},
        {"src": "topic:strollers", "dst": "product:beta"},
        {"src": "topic:compact", "dst": "product:beta"},
        {"src": "user:me", "dst": "product:gamma", "intensity": 2},
        {"src": "topic:strollers", "dst": "product:gamma"},
    ])

    # Single string topic works and breaks score ties alphabetically.
    single = store.recall("chat", user="user:me", topics="topic:strollers", k=2)
    assert [i["id"] for i in single] == ["product:gamma", "product:alpha"]

    # Duplicate topic names are not double-counted; multiple distinct topics combine.
    multi = store.recall(
        "chat",
        user="user:me",
        topics=["topic:strollers", "topic:strollers", "topic:compact"],
        k=5,
    )
    scores = {i["id"]: i["score"] for i in multi}
    assert scores["product:beta"] == pytest.approx(2.0)
    assert scores["product:alpha"] == pytest.approx(1.0)
    assert store.recall("chat", user="user:me", topics=["topic:strollers"], k=0) == []


def test_recall_respects_modulate(tmp_path):
    store = Store(tmp_path / "c.db", clock=Clock())
    store.events("chat", [
        {"src": "topic:strollers", "dst": "product:koala-trek", "intensity": 2},
        {"src": "topic:strollers", "dst": "product:brisa-duo", "intensity": 1},
    ])
    store.modulate("chat", [{"entity": "product:koala-trek", "attention": 0.05}])

    got = store.recall("chat", user="user:me", topics=["topic:strollers"], k=5)
    assert [i["id"] for i in got] == ["product:brisa-duo", "product:koala-trek"]


def test_server_and_store_recall_match(tmp_path, monkeypatch):
    store = Store(tmp_path / "c.db", clock=Clock())
    events = [
        {"src": "user:me", "dst": "topic:strollers"},
        {"src": "topic:strollers", "dst": "product:koala-trek"},
        {"src": "topic:strollers", "dst": "product:brisa-duo"},
        {"src": "user:me", "dst": "product:koala-trek", "intensity": 2},
    ]
    store.events("s", events)

    server = caudal.Server("http://caudal.test")

    def fake_send(method, path, body=None, params=None):
        assert method == "GET" and path == "/next"
        return {"items": store.next(params["space"], params["src"], k=int(params["k"]))}

    monkeypatch.setattr(server, "_send", fake_send)
    assert server.recall("s", user="user:me", topics=["topic:strollers"], k=5) == store.recall(
        "s", user="user:me", topics=["topic:strollers"], k=5
    )
    assert json.dumps(server.recall("s", user="user:me", topics=["topic:strollers"], k=5))

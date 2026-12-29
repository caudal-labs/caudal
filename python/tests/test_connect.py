"""Tests for caudal.connect() and the server client."""

from __future__ import annotations

import os
import socket
import uuid

import pytest

import caudal


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    for name in ("CAUDAL_URL", "CAUDAL_API_KEY", "CAUDAL_HALF_LIFE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CAUDAL_DB", str(tmp_path / "default.db"))


def test_no_url_means_embedded_in_caudal_db(tmp_path):
    mem = caudal.connect()
    assert isinstance(mem, caudal.Store) and mem.path == tmp_path / "default.db"
    mem.events("chat", [{"src": "user:me", "dst": "topic:strollers"}])
    assert caudal.connect().next("chat", "user:me") == [{"id": "topic:strollers", "score": 1.0}]


def test_db_argument_picks_the_file(tmp_path):
    assert caudal.connect(db=tmp_path / "mine.db").path == tmp_path / "mine.db"
    with pytest.raises(caudal.InvalidInput, match="not both"):
        caudal.connect("http://x", db=tmp_path / "mine.db")


def test_url_from_the_argument_or_the_environment(monkeypatch):
    mem = caudal.connect("http://h:8080/", "k")
    assert isinstance(mem, caudal.Server) and mem.url == "http://h:8080" and mem.api_key == "k"
    monkeypatch.setenv("CAUDAL_URL", "http://env:8080")
    monkeypatch.setenv("CAUDAL_API_KEY", "envkey")
    mem = caudal.connect()
    assert mem.url == "http://env:8080" and mem.api_key == "envkey"
    assert isinstance(caudal.connect(""), caudal.Store)  # an empty url turns the server off


def test_server_sends_the_api_calls(fake_caudal):
    mem = caudal.Server(fake_caudal.url, "secret")
    assert mem.events("s", [{"src": "u", "dst": "a"}])["accepted"] == 1
    assert mem.modulate("s", [{"entity": "a", "attention": 0.05}])["applied"] == 1
    assert mem.next("s", "u", 3) == [{"id": "topic:a", "score": 1.234567}]
    assert mem.focus("s", 2)[0]["id"] == "topic:a"
    assert mem.pathways("s", "u", k=4, mode="fast") == {"paths": [], "topEntities": [], "asOf": "t"}
    mem.delete("project:my app")
    ev, mod, nxt, foc, pw, dele = fake_caudal.requests
    assert (ev["method"], ev["path"], ev["body"]) == ("POST", "/api/v1/events",
                                                      {"space": "s", "events": [{"src": "u", "dst": "a"}]})
    assert ev["headers"]["Authorization"] == "Bearer secret"
    assert mod["body"] == {"space": "s", "modulations": [{"entity": "a", "attention": 0.05}]}
    assert (nxt["path"], nxt["params"]) == ("/api/v1/next", {"space": "s", "src": "u", "k": "3"})
    assert (foc["path"], foc["params"]) == ("/api/v1/focus", {"space": "s", "k": "2"})
    assert pw["body"] == {"space": "s", "start": "u", "k": 4, "mode": "fast"}
    assert (dele["method"], dele["path"]) == ("DELETE", "/api/v1/spaces/project%3Amy%20app")


def test_server_sends_min_score_only_when_given(fake_caudal):
    mem = caudal.Server(fake_caudal.url)
    mem.next("s", "u", 3, min_score=0.5)
    mem.focus("s", 2, min_score=0.5)
    mem.next("s", "u")
    mem.focus("s")
    assert [r["params"].get("minScore") for r in fake_caudal.requests] == ["0.5", "0.5", None, None]


def test_no_key_sends_no_header(fake_caudal):
    caudal.Server(fake_caudal.url).next("s", "u")
    assert "Authorization" not in fake_caudal.requests[0]["headers"]


@pytest.mark.parametrize("status,error", [(401, caudal.Unauthorized), (403, caudal.Unauthorized),
                                          (400, caudal.InvalidInput), (500, caudal.CaudalError)])
def test_server_errors(fake_caudal, status, error):
    fake_caudal.status = status
    with pytest.raises(error):
        caudal.Server(fake_caudal.url).next("s", "u")


def test_a_server_that_is_down_says_what_to_do():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # nothing listens here once the socket closes
    with pytest.raises(caudal.Unreachable, match="connect\\(\\) with no URL"):
        caudal.Server(f"http://127.0.0.1:{port}", timeout=2).next("s", "u")


def test_seed_is_embedded_only(fake_caudal):
    with pytest.raises(caudal.InvalidInput, match="embedded"):
        caudal.Server(fake_caudal.url).pathways("s", "u", seed=1)


def test_server_recall_ranks_topic_plus_user_scores(fake_caudal):
    fake_caudal.next_items = {
        "user:me": [
            {"id": "topic:strollers", "score": 2.0},
            {"id": "product:koala-trek", "score": 3.0},
            {"id": "product:brisa-duo", "score": 1.0},
        ],
        "topic:strollers": [
            {"id": "product:brisa-duo", "score": 1.0},
            {"id": "product:koala-trek", "score": 1.0},
        ],
    }
    got = caudal.Server(fake_caudal.url).recall("s", user="user:me", topics=["topic:strollers"], k=5)
    assert [i["id"] for i in got] == ["product:koala-trek", "product:brisa-duo"]
    assert got[0]["score"] == pytest.approx(4.0)
    assert got[1]["score"] == pytest.approx(2.0)
    assert [r["params"]["src"] for r in fake_caudal.requests] == ["user:me", "topic:strollers"]


@pytest.mark.skipif(not os.environ.get("CAUDAL_TEST_URL"), reason="set CAUDAL_TEST_URL to run")
def test_embedded_and_server_give_the_same_answers(tmp_path):
    """The same events through both modes give the same scores and order."""
    space = f"py-test:{uuid.uuid4().hex[:8]}"
    server = caudal.connect(os.environ["CAUDAL_TEST_URL"], os.environ.get("CAUDAL_TEST_KEY"))
    local = caudal.connect(db=tmp_path / "c.db")
    events = [{"src": "user:me", "dst": "topic:strollers", "intensity": 2},
              {"src": "user:me", "dst": "topic:cars"},
              {"src": "topic:strollers", "dst": "product:koala", "intensity": 3},
              {"src": "topic:strollers", "dst": "product:brisa"}]
    try:
        for mem in (server, local):
            mem.events(space, events)
            mem.modulate(space, [{"entity": "topic:cars", "attention": 0.05}])
        for call in (lambda m: m.next(space, "user:me", 5), lambda m: m.next(space, "topic:strollers", 5),
                     lambda m: m.focus(space, 10),
                     lambda m: m.next(space, "topic:strollers", 5, min_score=2),
                     lambda m: m.focus(space, 10, min_score=2),
                     lambda m: m.recall(space, user="user:me", topics=["topic:strollers"], k=5)):
            got, want = call(local), call(server)
            assert [i["id"] for i in got] == [i["id"] for i in want]
            assert [i["score"] for i in got] == pytest.approx([i["score"] for i in want], rel=1e-6)
    finally:
        server.delete(space)

"""Tests for the embedded engine: the shared cases, storage, and the MCP server on it."""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest
from mcp import Client

from caudal_mcp import embedded as eng
from caudal_mcp.server import LocalCaudal, build

CASES = json.loads((Path(__file__).resolve().parents[2] / "conformance" / "engine-cases.json").read_text())
CONF = {"url": None, "api_key": None, "space": "project:demo", "actor": "user:me"}


class Clock:
    def __init__(self, t: float = 1_000_000_020.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


def close(got, expect):
    """Same ids in the same order, and scores equal to 1e-9."""
    assert [i["id"] for i in got] == [i["id"] for i in expect]
    for g, e in zip(got, expect):
        assert g["score"] == pytest.approx(e["score"], abs=1e-9)


@pytest.mark.parametrize("case", CASES["cases"], ids=[c["name"] for c in CASES["cases"]])
def test_shared_case(case):
    """The answers in engine-cases.json, which the Java ConformanceTest checks too."""
    c = case["config"]
    space = eng.Space(eng.Config(decay_per_bucket=c["decayPerBucket"],
                                 min_score_to_keep=c.get("minScoreToKeep", eng.MIN_SCORE_TO_KEEP),
                                 max_edges=c.get("maxEdges", eng.MAX_EDGES)))
    for step in case["steps"]:
        if "apply" in step:
            eng.apply_events(space, step["apply"])
        elif "modulate" in step:
            eng.apply_modulations(space, step["modulate"])
        elif "next" in step:
            q = step["next"]
            close(eng.next_hops(space, q["src"], q["k"], q["bucket"]), step["expect"])
        elif "focus" in step:
            q = step["focus"]
            close(eng.focus(space, q["k"], q["bucket"]), step["expect"])
        elif "pathways" in step:
            q = step["pathways"]
            got = eng.pathways(space, q["start"], q["ants"], q["maxSteps"], q["k"], q["bucket"])
            assert got["paths"] == step["expect"]["paths"]
            close(got["topEntities"], step["expect"]["topEntities"])
        elif "edges" in step:
            assert sorted([e.src, e.dst] for e in space.edges.values()) == step["expect"]


def test_scores_survive_a_new_process_and_fade_with_time(tmp_path):
    clock = Clock()
    eng.Store(tmp_path / "c.db", clock=clock).events("s", [{"src": "u", "dst": "a", "intensity": 2}])
    again = eng.Store(tmp_path / "c.db", clock=clock)
    assert again.next("s", "u") == [{"id": "a", "score": 2.0}]
    clock.t += 810  # about one half-life at the default decay
    assert again.next("s", "u")[0]["score"] == pytest.approx(1.0, rel=0.01)


def test_half_life_from_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("CAUDAL_HALF_LIFE", "2m")
    clock = Clock()
    store = eng.Store(tmp_path / "c.db", clock=clock)
    store.events("s", [{"src": "u", "dst": "a", "intensity": 1}])
    clock.t += 120
    assert store.next("s", "u")[0]["score"] == pytest.approx(0.5)


@pytest.mark.parametrize("text,seconds", [("90s", 90), ("2m", 120), ("1h", 3600), ("1d", 86400), ("45", 45)])
def test_parse_duration(text, seconds):
    assert eng.parse_duration(text) == seconds


@pytest.mark.parametrize("text", ["", "fast", "0s", "-2m"])
def test_parse_duration_refuses(text):
    with pytest.raises(ValueError):
        eng.parse_duration(text)


def test_forget_fades_an_entity_and_undo_restores_it(tmp_path):
    store = eng.Store(tmp_path / "c.db", clock=Clock())
    store.events("s", [{"src": "u", "dst": "cars", "intensity": 3}, {"src": "u", "dst": "bikes", "intensity": 1}])
    store.modulate("s", [{"entity": "cars", "attention": 0.05}])
    assert [i["id"] for i in store.next("s", "u")] == ["bikes", "cars"]
    store.modulate("s", [{"entity": "cars", "attention": 1.0}])
    assert [i["id"] for i in store.next("s", "u")] == ["cars", "bikes"]


def test_spaces_are_separate_and_delete_clears_one(tmp_path):
    store = eng.Store(tmp_path / "c.db", clock=Clock())
    store.events("one", [{"src": "u", "dst": "a"}])
    store.events("two", [{"src": "u", "dst": "b"}])
    store.delete("one")
    assert store.next("one", "u") == [] and store.focus("two")[0]["id"] in ("u", "b")


def test_pathways_answer_like_the_server(tmp_path):
    store = eng.Store(tmp_path / "c.db", clock=Clock())
    store.events("s", [{"src": "u", "dst": "a"}, {"src": "a", "dst": "b"}])
    out = store.pathways("s", "u", k=3, mode="fast", seed=1)
    assert out["paths"][0] == {"nodes": ["u", "a", "b"], "score": 1.0}
    assert {i["id"] for i in out["topEntities"]} == {"a", "b"}


def test_bad_events_are_refused(tmp_path):
    store = eng.Store(tmp_path / "c.db", clock=Clock())
    with pytest.raises(ValueError, match="src and a dst"):
        store.events("s", [{"src": "u", "dst": " "}])
    with pytest.raises(ValueError, match="more than 0"):
        store.events("s", [{"src": "u", "dst": "a", "intensity": 0}])


def test_two_writers_on_one_file_lose_nothing(tmp_path):
    """The MCP server and the hooks write the same file from different processes."""
    path = tmp_path / "c.db"
    eng.Store(path)

    def write(n: int) -> None:
        store = eng.Store(path, clock=Clock())
        for _ in range(n):
            store.events("s", [{"src": "u", "dst": "a", "intensity": 1}])

    threads = [threading.Thread(target=write, args=(25,)) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert eng.Store(path, clock=Clock()).next("s", "u") == [{"id": "a", "score": 100.0}]


def data(result) -> dict:
    assert not result.is_error, result.content
    return json.loads(result.content[0].text)


async def test_mcp_tools_work_with_no_server(tmp_path):
    server = build(LocalCaudal(eng.Store(tmp_path / "c.db")), CONF)
    async with Client(server) as c:
        data(await c.call_tool("remember", {"entities": ["topic:stroller", "stroller:koala"], "strength": 2}))
        data(await c.call_tool("remember", {"entities": ["topic:stroller", "stroller:brisa"]}))
        data(await c.call_tool("remember", {"entities": ["topic:car", "car:velora"]}))
        top = data(await c.call_tool("what_matters", {"about": "topic:stroller"}))["items"]
        assert top[0]["id"] == "stroller:koala"
        data(await c.call_tool("forget", {"entities": ["topic:car", "car:velora"]}))
        mine = [i["id"] for i in data(await c.call_tool("what_matters", {"k": 10}))["items"]]
        assert mine.index("stroller:koala") < mine.index("car:velora")
        assert "topEntities" in data(await c.call_tool("paths", {"mode": "fast"}))


async def test_no_url_means_embedded(tmp_path):
    server = build(conf={**CONF, "db": str(tmp_path / "auto.db")})
    async with Client(server) as c:
        data(await c.call_tool("remember", {"entities": ["topic:a"]}))
    assert (tmp_path / "auto.db").exists()

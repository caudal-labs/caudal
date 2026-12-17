"""Tests for the Caudal MCP server, through a real MCP client.

Unit tests fake a Caudal server over HTTP (conftest.py). The live test runs only when
CAUDAL_TEST_URL points at a Caudal server, for example http://localhost:18080.
"""

from __future__ import annotations

import json
import os
import uuid

import socket

import caudal
import pytest
from mcp import Client

from caudal_mcp.server import build

CONF = {"url": "http://caudal.test", "api_key": "k", "space": "project:demo", "actor": "user:me"}


def server_with(fake, conf: dict = CONF):
    return build(caudal.Server(fake.url, conf["api_key"]), conf)


def data(result) -> dict:
    assert not result.is_error, result.content
    return json.loads(result.content[0].text)


async def test_lists_the_five_tools_with_instructions(fake_caudal):
    async with Client(server_with(fake_caudal)) as c:
        names = {t.name for t in (await c.list_tools()).tools}
        assert names == {"remember", "what_matters", "recall", "forget", "paths"}
        assert "what matters now" in c.instructions


async def test_remember_links_the_actor_and_every_pair(fake_caudal):
    fake = fake_caudal
    async with Client(server_with(fake)) as c:
        out = data(await c.call_tool("remember", {"entities": ["topic:a", " file:b ", "topic:a"], "strength": 2}))
    assert out["remembered"] == ["topic:a", "file:b"]
    body = fake.requests[-1]["body"]
    assert body["space"] == "project:demo"
    edges = {(e["src"], e["dst"], e["intensity"]) for e in body["events"]}
    assert edges == {("user:me", "topic:a", 2), ("user:me", "file:b", 2),
                     ("topic:a", "file:b", 2), ("file:b", "topic:a", 2)}
    assert fake.requests[-1]["headers"]["Authorization"] == "Bearer k"


async def test_what_matters_asks_next_from_the_topic_or_the_actor(fake_caudal):
    fake = fake_caudal
    async with Client(server_with(fake)) as c:
        out = data(await c.call_tool("what_matters", {"about": "topic:stroller", "k": 500}))
        await c.call_tool("what_matters", {})
    assert out["items"] == [{"id": "topic:a", "score": 1.2346}]
    first, second = fake.requests
    assert first["params"]["src"] == "topic:stroller" and first["params"]["k"] == "50"
    assert second["params"]["src"] == "user:me"


async def test_recall_asks_next_from_the_user_and_each_topic(fake_caudal):
    fake = fake_caudal
    async with Client(server_with(fake)) as c:
        out = data(await c.call_tool("recall", {"topics": ["topic:stroller", " topic:stroller "], "k": 500}))
    assert out["topics"] == ["topic:stroller"] and out["user"] == "user:me"
    srcs = sorted(r["params"]["src"] for r in fake.requests)
    assert srcs == ["topic:stroller", "user:me"]


async def test_forget_turns_down_and_undo_restores(fake_caudal):
    fake = fake_caudal
    async with Client(server_with(fake)) as c:
        await c.call_tool("forget", {"entities": ["topic:cars"]})
        await c.call_tool("forget", {"entities": ["topic:cars"], "undo": True, "space": "user:42"})
    assert fake.requests[0]["body"]["modulations"] == [{"entity": "topic:cars", "attention": 0.05}]
    assert fake.requests[1]["body"] == {"space": "user:42", "modulations": [{"entity": "topic:cars", "attention": 1.0}]}


async def test_errors_tell_the_agent_what_to_do(fake_caudal):
    fake_caudal.status = 401
    async with Client(server_with(fake_caudal)) as c:
        r = await c.call_tool("what_matters", {})
    assert r.is_error and "CAUDAL_API_KEY" in r.content[0].text

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]  # nothing listens here once the socket closes
    srv = build(caudal.Server(f"http://127.0.0.1:{port}", timeout=2), CONF)
    async with Client(srv) as c:
        r = await c.call_tool("remember", {"entities": ["topic:a"]})
        assert r.is_error and "docker compose" in r.content[0].text
        r = await c.call_tool("remember", {"entities": ["  "]})
        assert r.is_error and "at least one" in r.content[0].text


@pytest.mark.skipif(not os.environ.get("CAUDAL_TEST_URL"), reason="set CAUDAL_TEST_URL to run")
async def test_live_round_trip():
    conf = {**CONF, "url": os.environ["CAUDAL_TEST_URL"], "api_key": os.environ.get("CAUDAL_TEST_KEY"),
            "space": f"mcp-test:{uuid.uuid4().hex[:8]}"}
    async with Client(build(conf=conf)) as c:
        data(await c.call_tool("remember", {"entities": ["topic:stroller", "stroller:koala"], "strength": 2}))
        data(await c.call_tool("remember", {"entities": ["topic:stroller", "stroller:brisa"]}))
        data(await c.call_tool("remember", {"entities": ["topic:car", "car:velora"]}))
        top = data(await c.call_tool("what_matters", {"about": "topic:stroller"}))["items"]
        assert top[0]["id"] == "stroller:koala"
        data(await c.call_tool("forget", {"entities": ["topic:car", "car:velora"]}))
        mine = [i["id"] for i in data(await c.call_tool("what_matters", {"k": 10}))["items"]]
        assert mine.index("stroller:koala") < mine.index("car:velora")
        assert "topEntities" in data(await c.call_tool("paths", {"mode": "fast"}))
    caudal.Server(conf["url"], conf["api_key"]).delete(conf["space"])
